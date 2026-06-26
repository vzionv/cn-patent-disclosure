#!/usr/bin/env python3
"""验证中文专利交底书五件套 DOCX 草案的完整性和常见规范风险。"""
from __future__ import annotations

import argparse
import json
import re
import zipfile
from dataclasses import asdict, dataclass
from io import BytesIO
from pathlib import Path
from typing import List

from docx import Document
from PIL import Image

REQUIRED = ["权利要求书.docx", "说明书.docx", "说明书附图.docx", "说明书摘要.docx", "摘要附图.docx"]
BANNED = [
    "本文件为", "教学示例", "不构成法律", "我们的方法", "本文提出", "本论文", "本文", "we propose",
    "内部工具", "提示词", "技能仓库", "Skill", "Agent", "WebSearch", "Playwright",
    "cnipa_epub", "mermaid_render", "md_to_docx", "assemble_patent_package",
]
SPEC_SECTIONS = ["技术领域", "背景技术", "发明内容", "附图说明", "具体实施方式"]


@dataclass
class Issue:
    severity: str
    file: str
    message: str


def doc_text(path: Path) -> str:
    try:
        doc = Document(path)
        chunks = [p.text for p in doc.paragraphs]
        for table in doc.tables:
            for row in table.rows:
                chunks.append("\t".join(cell.text for cell in row.cells))
        return "\n".join(chunks)
    except Exception as exc:
        return f"[[READ_ERROR:{exc}]]"


def count_cjk(text: str) -> int:
    return len(re.findall(r"[\u4e00-\u9fff]", text))


def image_parts(path: Path) -> List[tuple[str, bytes]]:
    out: List[tuple[str, bytes]] = []
    with zipfile.ZipFile(path) as zf:
        for name in zf.namelist():
            if name.startswith("word/media/"):
                out.append((name, zf.read(name)))
    return out


def bw_stats(blob: bytes, tolerance: int) -> tuple[int, int, float]:
    img = Image.open(BytesIO(blob)).convert("RGBA")
    total = 0
    non_bw = 0
    for r, g, b, a in img.getdata():
        if a == 0:
            continue
        total += 1
        is_black = r <= tolerance and g <= tolerance and b <= tolerance
        is_white = r >= 255 - tolerance and g >= 255 - tolerance and b >= 255 - tolerance
        if not (is_black or is_white):
            non_bw += 1
    ratio = non_bw / total if total else 0.0
    return total, non_bw, ratio


def claim_numbers(text: str) -> List[int]:
    nums = re.findall(r"(?:^|\n)\s*(\d+)\s*[、.．]", text)
    return [int(n) for n in nums]


def validate_package(root: Path, tolerance: int = 10, max_non_bw_ratio: float = 0.001) -> dict:
    issues: List[Issue] = []
    root = root.resolve()
    for fn in REQUIRED:
        p = root / fn
        if not p.exists():
            issues.append(Issue("critical", fn, "缺少必要文件"))
        elif p.stat().st_size == 0:
            issues.append(Issue("critical", fn, "文件为空"))

    texts = {fn: doc_text(root / fn) for fn in REQUIRED if (root / fn).exists()}

    abs_text = re.sub(r"\s+", "", texts.get("说明书摘要.docx", ""))
    cjk = count_cjk(abs_text)
    if not abs_text:
        issues.append(Issue("critical", "说明书摘要.docx", "说明书摘要为空"))
    elif cjk > 300:
        issues.append(Issue("critical", "说明书摘要.docx", f"说明书摘要超过 300 个中文字：{cjk}"))
    if any(x in abs_text for x in ["权利要求", "其特征在于"]):
        issues.append(Issue("important", "说明书摘要.docx", "摘要疑似写成权利要求口径"))

    claims = texts.get("权利要求书.docx", "")
    nums = claim_numbers(claims)
    if not nums:
        issues.append(Issue("critical", "权利要求书.docx", "未检测到编号权利要求"))
    else:
        expected = list(range(1, len(nums) + 1))
        if nums != expected:
            issues.append(Issue("important", "权利要求书.docx", f"权利要求编号不连续：{nums}"))
        if len(nums) < 2:
            issues.append(Issue("important", "权利要求书.docx", "权利要求数量较少，缺少从属后备层级"))
        if "其特征在于" not in claims:
            issues.append(Issue("important", "权利要求书.docx", "未检测到常见限定语“其特征在于”"))

    spec = texts.get("说明书.docx", "")
    for section in SPEC_SECTIONS:
        if section not in spec:
            issues.append(Issue("important", "说明书.docx", f"未检测到说明书章节：{section}"))
    if "图" in spec and "附图说明" not in spec:
        issues.append(Issue("important", "说明书.docx", "正文引用附图但未检测到附图说明"))

    for fn, text in texts.items():
        lower_text = text.lower()
        for phrase in BANNED:
            hay = lower_text if phrase.lower() != phrase else lower_text
            if phrase.lower() in hay:
                issues.append(Issue("important", fn, f"检测到不宜进入正式文本的词语：{phrase}"))

    for fn in ["说明书附图.docx", "摘要附图.docx"]:
        path = root / fn
        if not path.exists():
            continue
        try:
            imgs = image_parts(path)
        except Exception as exc:
            issues.append(Issue("critical", fn, f"无法检查图片：{exc}"))
            continue
        if fn == "说明书附图.docx" and not imgs:
            issues.append(Issue("critical", fn, "未检测到说明书附图图片"))
        if fn == "摘要附图.docx" and len(imgs) != 1:
            issues.append(Issue("critical", fn, f"摘要附图默认应只有一张图片，当前为 {len(imgs)} 张"))
        for name, blob in imgs:
            try:
                total, non_bw, ratio = bw_stats(blob, tolerance=tolerance)
                if total == 0:
                    issues.append(Issue("important", fn, f"图片 {name} 无有效像素"))
                elif ratio > max_non_bw_ratio:
                    issues.append(Issue("critical", fn, f"图片 {name} 不符合严格黑白要求：非黑白比例 {ratio:.4%}，像素 {non_bw}/{total}"))
            except Exception as exc:
                issues.append(Issue("important", fn, f"图片 {name} 无法进行黑白检测：{exc}"))

    crit = sum(1 for i in issues if i.severity == "critical")
    imp = sum(1 for i in issues if i.severity == "important")
    status = "pass" if crit == 0 and imp == 0 else ("fail" if crit else "warning")
    return {
        "status": status,
        "critical_count": crit,
        "important_count": imp,
        "issue_count": len(issues),
        "issues": [asdict(i) for i in issues],
    }


def parse_args() -> argparse.Namespace:
    ap = argparse.ArgumentParser(description="验证中文专利五件套 DOCX 草案。")
    ap.add_argument("package_dir", type=Path)
    ap.add_argument("--json", nargs="?", const="-", default=None, help="输出 JSON。可不带路径打印到 stdout，也可带路径写入文件。")
    ap.add_argument("--tolerance", type=int, default=10, help="黑白像素容差，默认 10。")
    ap.add_argument("--max-non-bw-ratio", type=float, default=0.001, help="允许的非黑白像素比例，默认 0.001。")
    return ap.parse_args()


def main() -> int:
    args = parse_args()
    result = validate_package(args.package_dir, args.tolerance, args.max_non_bw_ratio)
    if args.json is not None:
        payload = json.dumps(result, ensure_ascii=False, indent=2)
        if args.json == "-":
            print(payload)
        else:
            out = Path(args.json)
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_text(payload + "\n", encoding="utf-8")
            print(f"WROTE {out}")
    else:
        print(f"status: {result['status']}")
        for issue in result["issues"]:
            print(f"[{issue['severity']}] {issue['file']}: {issue['message']}")
    return 0 if result["status"] == "pass" else 1


if __name__ == "__main__":
    raise SystemExit(main())
