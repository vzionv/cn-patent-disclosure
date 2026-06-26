# 专利项目清单与一致性中控

## 目标

复杂案件不得只依赖正文自然语言记忆。应建立 `patent_manifest.json` 作为单一事实源，记录术语、权利要求特征、附图、附图标号、支持位置和查新风险。交底书、五件套、附图和检查报告都应从该清单同步或反向校验。

该清单不是正式申请文件，不交给审查员；它用于约束 Agent 不编造、不漏改、不让附图标号和正文脱节。

## 何时必须建立

满足任一条件即建立：

- 用户要求完整申请文件草案或提交级交底书；
- 有两张以上附图，或任一附图包含三个以上标号；
- 权利要求超过 5 项；
- 涉及算法、系统、硬件、流程、模块协同或多个实施例；
- 已有查新报告，需要把区别特征落实到权利要求；
- 用户反复迭代、补图、改名或调整保护范围。

简单咨询、标题建议或单段审查可以不建立，但不得声称已完成图文一致性校验。

## 推荐文件名

默认放在案件目录：

```text
work/<case-id>/patent_manifest.json
```

若用户或项目更喜欢 YAML，可以使用 `patent_manifest.yaml`；自动校验脚本默认支持 JSON，YAML 需本地安装 PyYAML。

## 最小结构

```json
{
  "case_id": "case-001",
  "invention_title": "一种……方法及系统",
  "terms": [
    {
      "id": "data-acquisition-module",
      "name": "数据获取模块",
      "aliases": ["采集模块"],
      "forbidden_aliases": ["数据采集器"]
    }
  ],
  "claims": [
    {
      "id": "claim-1",
      "number": 1,
      "type": "method",
      "features": [
        {
          "id": "c1-f1",
          "text": "获取多源传感数据",
          "terms": ["multi-source-sensor-data"],
          "figures": ["fig-2:S101"],
          "support": ["说明书/具体实施方式/段落12"]
        }
      ]
    }
  ],
  "figures": [
    {
      "id": "fig-1",
      "number": "图1",
      "title": "系统结构示意图",
      "type": "system",
      "source": "figures/fig1.svg",
      "abstract_candidate": true,
      "numerals": [
        {
          "label": "101",
          "term": "data-acquisition-module",
          "name": "数据获取模块",
          "bbox": [0.12, 0.20, 0.18, 0.08],
          "target": [0.21, 0.24]
        }
      ]
    }
  ],
  "prior_art": [
    {
      "id": "pa-1",
      "publication": "CN……A",
      "title": "……",
      "risk": "high",
      "distinguishing_features": ["c1-f2", "c1-f3"]
    }
  ]
}
```

字段说明：

| 字段 | 含义 | 规则 |
| --- | --- | --- |
| `terms[].id` | 稳定术语 ID | 小写短横线；不随正文措辞改变 |
| `terms[].name` | 正式中文术语 | 权利要求、说明书、摘要和附图标号表统一使用 |
| `claims[].features[]` | 权利要求特征拆分 | 每个特征应有材料或说明书支持 |
| `figures[].number` | 图号 | 用“图1”“图2”；多图连续 |
| `figures[].numerals[].label` | 附图标号 | 模块/部件用 101、102；步骤用 S101、S102 |
| `bbox` | 标号或对象框归一化坐标 | `[x, y, w, h]`，均为 0～1；用于脚本约束位置和重绘 |
| `target` | 引线或对象锚点 | `[x, y]`，均为 0～1；没有引线可省略 |

## 附图生成约束

当 Agent 需要新绘图或重绘时，应先写 manifest，再生成图。不要先画图再凭肉眼补标号。

建议流程：

1. 从权利要求和实施例列出应入图的模块/步骤；
2. 在 manifest 中确定图号、图名、标号、术语和可选坐标；
3. 用 Graphviz、Mermaid、SVG 或 Python 绘图脚本生成黑白线稿；
4. 图中标号来自 manifest，不在绘图代码中另起一套编号；
5. 生成后运行 `validate_patent_manifest.py`；
6. 将缺失标号、重复标号、未解释标号列入检查报告。

坐标不是为了追求美术排版，而是为了约束“101 到底贴在哪个对象旁边”。如果坐标未知，先使用 `bbox: null` 或省略，并把该图标记为需要人工复核。

## 文字生成约束

生成或修改正文时：

- 权利要求中的每个核心特征应写入 `claims[].features[]`；
- 说明书具体实施方式应解释每个 `figures[].numerals[]`；
- 附图说明只写图名，不替代标号解释；
- 摘要中如出现附图标号，应与 manifest 一致并加括号；
- 改名、删图、改权利要求后必须同步 manifest。

## 校验脚本

```bash
python scripts/validate_patent_manifest.py work/<case-id>/patent_manifest.json --text 技术交底书.md --json -
```

如已拆分五件套：

```bash
python scripts/validate_patent_manifest.py work/<case-id>/patent_manifest.json --package-dir 输出目录 --json 输出目录/manifest_validation.json
```

结果：

- `fail`：存在 critical，交付前必须修；
- `warning`：可交付给代理师讨论，但检查报告必须说明风险；
- `pass`：自动一致性检查未发现问题，仍需人工复核法律策略。

## 常见错误

| 错误 | 后果 | 处理 |
| --- | --- | --- |
| 图中有 101，正文未解释 | 形式问题或理解障碍 | 补写具体实施方式或删除标号 |
| 正文写“控制模块102”，图中没有 102 | 图文不一致 | 补图或改正文 |
| 同一标号跨图对应不同术语 | 严重混乱 | 统一术语或改标号 |
| 权利要求特征没有支持位置 | 支持性风险 | 补实施方式或删特征 |
| 摘要附图不是说明书附图之一 | 摘要附图风险 | 选用说明书附图中最能反映核心方案的一张 |
| bbox/target 超出 0～1 | 自动绘图位置不可用 | 修正归一化坐标 |
