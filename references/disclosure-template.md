# 交底书模板与五件套拆分

## 母稿与拆分关系

技术交底书是母文档。五件套草案应从母稿拆分，或者拆分后反向回写母稿，保证一致。

复杂案件应同时维护 `patent_manifest.json`。母稿、五件套和正式附图中的术语、权利要求特征、图号、标号和支持位置，应能由 manifest 生成或反向校验。

母稿建议章节：

```markdown
# 技术交底书

## 一、基本信息

## 二、说明书摘要

## 三、摘要附图

## 四、权利要求书

## 五、说明书
### 1. 技术领域
### 2. 背景技术
### 3. 发明内容
#### 3.1 要解决的技术问题
#### 3.2 技术方案
#### 3.3 有益效果
### 4. 附图说明
### 5. 具体实施方式

## 六、说明书附图

## 七、技术关键点和可保护点说明

## 八、权利要求支持矩阵
```

五件套拆分对应：

| 输出文件 | 来源章节 |
| --- | --- |
| `说明书摘要.docx` | 二、说明书摘要 |
| `摘要附图.docx` | 三、摘要附图 |
| `权利要求书.docx` | 四、权利要求书 |
| `说明书.docx` | 五、说明书 |
| `说明书附图.docx` | 六、说明书附图 |

## Markdown 写法要求

为了脚本稳定拆分，母稿 Markdown 应包含以下标题之一：

```markdown
## 说明书摘要
## 摘要附图
## 权利要求书
## 说明书
## 说明书附图
```

可以在标题前加中文序号，例如“## 二、说明书摘要”。脚本会识别常见别名。

图片使用 Markdown 图片语法：

```markdown
![图1 系统结构示意图](figures/fig1.png)
```

图片路径应相对母稿 Markdown 所在目录。

## 生成脚本

```bash
python scripts/assemble_patent_package.py --input 技术交底书.md --output-dir 输出目录 --keep-md
```

脚本将生成母稿 DOCX 和可识别章节对应的五件套 DOCX。生成后必须运行：

```bash
python scripts/validate_cn_patent_package.py 输出目录 --json 输出目录/validation.json
python scripts/validate_patent_manifest.py patent_manifest.json --package-dir 输出目录 --json 输出目录/manifest-validation.json
```

## 缺章处理

若母稿缺少某一章节：

- 不要悄悄交付不完整五件套；
- 在检查报告中标记 critical；
- 回到成稿阶段补齐章节；
- 重新拆分并验证。

## 交付建议

若用户只需要交底书，交付：

- `技术交底书.docx`
- `提交前检查报告.md`

若用户要求完整申请文件草案，交付：

- `技术交底书.docx`
- `权利要求书.docx`
- `说明书.docx`
- `说明书附图.docx`
- `说明书摘要.docx`
- `摘要附图.docx`
- `patent_manifest.json`
- `提交前检查报告.md`

对外交付前删除内部矩阵和检查摘要，或按用户要求保留为附件。
