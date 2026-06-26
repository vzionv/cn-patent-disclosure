# 脚本说明

本目录存放可重复执行的辅助脚本。技能主流程由 `SKILL.md` 和 `references/` 控制；脚本只负责材料转换、查新抓取、图/公式渲染、DOCX 生成、五件套验证和迭代记录。对外交付文档不得出现脚本名或执行日志。

## 推荐流水线

### 1. 读取用户材料

```bash
python scripts/docx_to_md.py --input 原始材料.docx --output work/materials/原始材料.md
python scripts/pptx_to_md.py --input 评审材料.pptx --output work/materials/评审材料.md
python scripts/docx_outline.py 原始交底书.docx --output work/materials/outline.json
```

用途：把 Word/PPT/已有交底书转成可读文本，抽取图片数量、标题层级和媒体文件，供材料扫描阶段使用。

### 2. 查新

```bash
pip install -r scripts/requirements-cnipa.txt
python -m playwright install chromium
python scripts/cnipa_epub_search.py 检索词
```

Agent 应按 `references/prior-art-search.md` 的规则，一轮只查一个语义块，多轮结果按公开号/链接去重合并。解析标准输出中的 `EPUB_HITS_JSON:`，不要把 stderr 中的提示误判为失败。

### 3. 图与公式渲染

```bash
python scripts/math_render.py -i 技术交底书.md -o 技术交底书_math.md
python scripts/mermaid_render.py -i 技术交底书_math.md -o 技术交底书_rendered.md --no-docx
```

用途：把 LaTeX 公式和 Mermaid 图转成 Word 可嵌入图片。正式专利附图仍应按黑白线条图审查；Mermaid 图只能作为结构图生成方式之一，不得替代用户已提供的合规 VISIO/线稿图。

### 4. 生成母稿和五件套

```bash
python scripts/assemble_patent_package.py --input 技术交底书.md --output-dir 输出目录
```

输出通常包括：

- `技术交底书.md`
- `技术交底书.docx`
- `权利要求书.docx`
- `说明书.docx`
- `说明书附图.docx`
- `说明书摘要.docx`
- `摘要附图.docx`

若用户只需要交底书，可只交付母稿；若用户需要申请文件草案，再交付五件套。

### 5. 提交前验证

```bash
python scripts/validate_cn_patent_package.py 输出目录 --json 输出目录/validation.json
python scripts/validate_patent_manifest.py patent_manifest.json --package-dir 输出目录 --json 输出目录/manifest-validation.json
```

检查内容包括：

- 五件套是否齐全；
- 说明书摘要是否超过 300 个中文字；
- 权利要求编号是否连续；
- 说明书是否包含技术领域、背景技术、发明内容、附图说明、具体实施方式；
- 说明书附图和摘要附图是否存在图片；
- 摘要附图是否默认只有一张；
- 附图是否存在彩色、灰度、阴影、渐变、截图等风险；
- 文档中是否含有脚本名、技能名、内部流程、提示词或对话痕迹。
- `patent_manifest.json` 中术语、权利要求特征、图号、标号、支持位置是否完整且与正文可对照。

验证结果分为 `pass`、`warning`、`fail`。`fail` 不得作为提交级草案交付；`warning` 可交付但必须在检查报告中说明。

## 主要脚本

| 脚本 | 用途 | 常用阶段 |
| --- | --- | --- |
| `docx_to_md.py` | Word 转 Markdown，并抽取图片 | 材料扫描 |
| `pptx_to_md.py` | PowerPoint 转 Markdown，并抽取图片和备注 | 材料扫描 |
| `docx_outline.py` | 提取 DOCX 标题结构、段落数、图片数 | 示例/既有稿分析 |
| `cnipa_epub_search.py` | 公布公告检索与结果解析，输出 JSON | 查新 |
| `cnipa_epub_crawler.py` | 抓取公布公告结果页并保存 HTML | 调试或人工复核 |
| `cnipa_epub_parse.py` | 解析已保存的公布公告 HTML | 调试或离线复核 |
| `math_render.py` | LaTeX 公式转 PNG | 成稿渲染 |
| `mermaid_render.py` | Mermaid 图转 PNG，并可调用 Word 生成 | 成稿渲染 |
| `md_to_docx.py` | Markdown 转 DOCX | 文档生成 |
| `assemble_patent_package.py` | 从母稿组装交底书和五件套 DOCX | 最终交付 |
| `validate_cn_patent_package.py` | 对五件套和规范风险做自动检查 | 提交前自检 |
| `validate_patent_manifest.py` | 检查结构化事实源、权利要求特征、附图标号和正文一致性 | 提交前自检 |
| `iteration_dialog_log.py` | 记录每轮合并或纠错摘要 | 迭代修订 |

## Office 转 Markdown

### Word

```bash
python scripts/docx_to_md.py --input path/to/文件.docx --output work/materials/文件.md
```

说明：

- 默认抽取图片到同目录媒体文件夹；
- 只支持 `.docx`，不支持旧版 `.doc`；
- WMF/EMF、复杂文本框、页眉页脚、批注和修订痕迹可能需要人工复核；
- 转换后的 Markdown 供材料扫描使用，不等同于最终交付排版。

### PowerPoint

```bash
python scripts/pptx_to_md.py --input path/to/文件.pptx --output work/materials/文件.md
```

说明：

- 按幻灯片页输出文本、表格、图片和备注；
- SmartArt、嵌入对象、图表若未以普通图片存在，可能不会被完整抽取；
- 重要流程图或结构图建议由用户另存为 PNG/SVG/PDF 后一并提供。

## 公布公告检索脚本

### `cnipa_epub_search.py`

推荐用于 Agent 查新。它完成抓取和解析，并把结果作为一行 JSON 输出：

```bash
python scripts/cnipa_epub_search.py 负载感知调度
```

输出示例：

```text
EPUB_HITS_JSON:[{"title":"...","pub_number":"CN...A","link":"...","abstract":"..."}]
```

注意：

- stdout 中 `EPUB_HITS_JSON:` 后的 JSON 是解析依据；
- stderr 中 `EPUB_NOTE:`、`EPUB_HINT:`、`EPUB_MERGE:` 是提示，不等于失败；
- Windows/PowerShell 出现中文乱码时，优先设置 UTF-8 环境，不要把乱码 stderr 写进交底书；
- 查新记录应保留公开号、标题、来源 URL 和消化摘要后的技术概括。

### `cnipa_epub_crawler.py` 与 `cnipa_epub_parse.py`

用于调试和人工复核：

```bash
python scripts/cnipa_epub_crawler.py 检索词 --output work/epub.html
python scripts/cnipa_epub_parse.py work/epub.html
```

若正式检索只需要结果 JSON，优先使用 `cnipa_epub_search.py`。

## 图与公式渲染

### Mermaid

```bash
cd scripts
npm install
cd ..
python scripts/mermaid_render.py -i draft.md -o rendered.md --docx rendered.docx
```

脚本会查找本地 `mmdc`、PATH 中的 `mmdc` 或 `npx`。若 Puppeteer 报缺少浏览器，可在 `scripts/` 下安装 headless chrome。

使用约束：

- 交底书中的系统框图、流程图可以用 Mermaid 生成初稿；
- 正式说明书附图应按黑白线条图要求复核；
- 若用户提供 VISIO 导出的合规图，优先使用用户图，不强制重画；
- 渲染失败时保留源码并继续生成文档，但必须在检查报告中提示。

### 公式

```bash
python scripts/math_render.py -i draft.md -o draft_math.md
```

说明：

- 支持常见 `$...$`、`$$...$$`、`\(...\)`、`\[...\]`；
- 渲染失败时保留原文；
- 公式图片用于 Word 显示，正文仍应保留公式含义和符号解释。

## Markdown 转 Word

```bash
python scripts/md_to_docx.py --input 技术交底书.md --output 技术交底书.docx
```

支持标题、段落、列表、简单表格、代码块、引用、分隔线和图片。图片路径默认相对 Markdown 文件所在目录。

若需要固定所内模板、页眉页脚、审查意见批注或修订痕迹，可在生成后由用户或代理机构套用模板。

## 五件套组装脚本

```bash
python scripts/assemble_patent_package.py --input 技术交底书.md --output-dir 输出目录
```

母稿应至少包含以下一级或二级标题：

- `说明书摘要`
- `摘要附图`
- `权利要求书`
- `说明书`
- `说明书附图`

若标题不完整，脚本会尽量生成母稿，但五件套可能缺章。运行后必须执行验证脚本。

## 五件套验证脚本

```bash
python scripts/validate_cn_patent_package.py 输出目录
```

建议在每次交付前运行。自动检查不能替代专利代理师审查，但能拦截常见低级错误：摘要超字、附图非黑白、文件缺失、权利要求编号异常、正文带内部痕迹等。

## Manifest 一致性验证脚本

```bash
python scripts/validate_patent_manifest.py patent_manifest.json --text 技术交底书.md
python scripts/validate_patent_manifest.py patent_manifest.json --package-dir 输出目录 --json 输出目录/manifest-validation.json
```

建议在生成正式附图、修改权利要求或拆分五件套后运行。它检查：

- 术语 `id`、名称、禁用别名是否冲突；
- 权利要求编号和特征支持位置是否完整；
- 图号是否连续；
- 标号是否重复、格式是否异常；
- 标号名称是否与术语表一致；
- 标号和名称是否能在正文或五件套文本中找到；
- 相对坐标 `bbox`、`target` 是否落在 0 到 1 范围内。

该脚本不读取图片内部文字；正式附图应由生成脚本或人工将标号来源固定为 manifest，并在导出后用本脚本校验正文对应关系。

## 迭代记录

```bash
python scripts/iteration_dialog_log.py --case-dir 输出目录 --kind merge --user "补充了实施例" --summary "已合并实施例并更新权利要求支持矩阵" --artifacts "技术交底书.docx"
```

每轮修订后记录：时间、用户要求摘要、本轮修改摘要、交付物。记录文件用于内部追溯，不写入正式交底书正文。

## 扩展脚本时的规则

- 新脚本必须能通过 `python -m py_compile`；
- 新依赖写入根目录 `requirements.txt` 或 `scripts/requirements-cnipa.txt`；
- 不要在脚本中硬编码密钥、账号、申请人信息或用户隐私；
- 输出文件名尽量使用中文业务名称，但脚本参数和日志保持清晰；
- 任何脚本失败都应返回明确错误，不能静默生成不完整交付物。
