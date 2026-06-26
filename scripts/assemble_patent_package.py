#!/usr/bin/env python3
"""从章节化 Markdown 组装中文专利技术交底书母稿和五件套 DOCX 草案。"""
from __future__ import annotations

import argparse
import re
import shutil
from pathlib import Path
from typing import Dict, Iterable, List, Tuple

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Inches, Pt, RGBColor

SECTION_ALIASES = {
    "说明书摘要": "说明书摘要",
    "摘要": "说明书摘要",
    "摘要附图": "摘要附图",
    "权利要求书": "权利要求书",
    "权利要求": "权利要求书",
    "说明书": "说明书",
    "说明书附图": "说明书附图",
    "附图": "说明书附图",
}
ORDER = ["说明书摘要", "摘要附图", "权利要求书", "说明书", "说明书附图"]
IMAGE_RE = re.compile(r"!\[([^\]]*)\]\(([^)]+)\)")
HEADING_RE = re.compile(r"^(#{1,6})\s+(.+?)\s*$")
BOLD_RE = re.compile(r"\*\*(.+?)\*\*")


def norm_title(text: str) -> str:
    text = text.strip()
    text = re.sub(r"^[第]?[一二三四五六七八九十0-9]+[章节部分]?[、.．:：\s]+", "", text)
    return SECTION_ALIASES.get(text, text)


def split_sections(md: str) -> Tuple[str, Dict[str, str]]:
    lines = md.splitlines()
    intro: List[str] = []
    sections: Dict[str, List[str]] = {}
    current: str | None = None
    for line in lines:
        m = HEADING_RE.match(line)
        if m:
            title = norm_title(m.group(2))
            if title in ORDER:
                current = title
                sections.setdefault(current, [])
                continue
        if current is None:
            intro.append(line)
        else:
            sections[current].append(line)
    return "\n".join(intro).strip(), {k: "\n".join(v).strip() for k, v in sections.items()}


def configure_doc(doc: Document) -> None:
    sec = doc.sections[0]
    sec.top_margin = Inches(1.0)
    sec.bottom_margin = Inches(1.0)
    sec.left_margin = Inches(1.0)
    sec.right_margin = Inches(1.0)
    styles = doc.styles
    styles["Normal"].font.name = "SimSun"
    styles["Normal"].font.size = Pt(12)
    styles["Normal"].font.color.rgb = RGBColor(0, 0, 0)
    for name in ["Title", "Heading 1", "Heading 2", "Heading 3"]:
        styles[name].font.name = "SimHei"
        styles[name].font.color.rgb = RGBColor(0, 0, 0)
    styles["Title"].font.size = Pt(16)
    styles["Heading 1"].font.size = Pt(15)
    styles["Heading 2"].font.size = Pt(14)
    styles["Heading 3"].font.size = Pt(12)


def add_runs_with_bold(paragraph, text: str) -> None:
    pos = 0
    for m in BOLD_RE.finditer(text):
        if m.start() > pos:
            paragraph.add_run(text[pos:m.start()])
        run = paragraph.add_run(m.group(1))
        run.bold = True
        pos = m.end()
    if pos < len(text):
        paragraph.add_run(text[pos:])


def add_paragraph_text(doc: Document, text: str, style: str | None = None) -> None:
    p = doc.add_paragraph(style=style)
    p.paragraph_format.line_spacing = 1.5
    add_runs_with_bold(p, text)


def add_image(doc: Document, alt: str, image_path: Path) -> None:
    if not image_path.exists():
        add_paragraph_text(doc, f"[缺失图片：{image_path}]")
        return
    try:
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        run = p.add_run()
        run.add_picture(str(image_path), width=Inches(5.8))
        if alt:
            cap = doc.add_paragraph(alt)
            cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
    except Exception as exc:
        add_paragraph_text(doc, f"[图片插入失败：{image_path}；{exc}]")


def add_markdown(doc: Document, content: str, base_dir: Path) -> None:
    in_code = False
    for raw in content.splitlines():
        line = raw.rstrip()
        if not line:
            continue
        if line.strip().startswith("```"):
            in_code = not in_code
            continue
        if in_code:
            add_paragraph_text(doc, line, style=None)
            continue
        img = IMAGE_RE.search(line)
        if img:
            alt, rel = img.group(1).strip(), img.group(2).strip().strip('"')
            path = Path(rel)
            if not path.is_absolute():
                path = base_dir / path
            add_image(doc, alt, path)
            rest = IMAGE_RE.sub("", line).strip()
            if rest:
                add_paragraph_text(doc, rest)
            continue
        m = HEADING_RE.match(line)
        if m:
            level = min(len(m.group(1)), 3)
            doc.add_heading(m.group(2).strip(), level=level)
            continue
        if line.startswith(("- ", "* ")):
            add_paragraph_text(doc, line[2:].strip(), style="List Bullet")
            continue
        if re.match(r"^\d+[.、．]\s+", line):
            add_paragraph_text(doc, re.sub(r"^\d+[.、．]\s+", "", line), style="List Number")
            continue
        add_paragraph_text(doc, line)


def build_docx(title: str, sections: Iterable[Tuple[str, str]], base_dir: Path, out_path: Path, include_section_titles: bool = True) -> None:
    section_list = list(sections)
    doc = Document()
    configure_doc(doc)
    if title:
        h = doc.add_paragraph()
        h.alignment = WD_ALIGN_PARAGRAPH.CENTER
        r = h.add_run(title)
        r.bold = True
        r.font.size = Pt(16)
        r.font.color.rgb = RGBColor(0, 0, 0)
    for name, content in section_list:
        if include_section_titles:
            doc.add_heading(name, level=1)
        add_markdown(doc, content, base_dir)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    doc.save(out_path)


def parse_args() -> argparse.Namespace:
    ap = argparse.ArgumentParser(description="从 Markdown 生成中文专利交底书与五件套 DOCX 草案。")
    ap.add_argument("input_pos", nargs="?", type=Path, help="母稿 Markdown 路径。")
    ap.add_argument("--input", dest="input_opt", type=Path, help="母稿 Markdown 路径。")
    ap.add_argument("--output-dir", type=Path, default=Path("patent_package"))
    ap.add_argument("--mother-name", default="技术交底书.docx")
    ap.add_argument("--keep-md", action="store_true", help="将源 Markdown 复制为 技术交底书.md。")
    return ap.parse_args()


def main() -> int:
    args = parse_args()
    input_path = args.input_opt or args.input_pos
    if input_path is None:
        raise SystemExit("缺少输入文件：请传入 Markdown 路径或使用 --input。")
    if not input_path.exists():
        raise SystemExit(f"输入文件不存在：{input_path}")

    md = input_path.read_text(encoding="utf-8")
    _intro, sections = split_sections(md)
    missing = [s for s in ORDER if s not in sections]
    args.output_dir.mkdir(parents=True, exist_ok=True)
    base = input_path.parent

    mother_sections = [(s, sections.get(s, "")) for s in ORDER if s in sections]
    build_docx("技术交底书", mother_sections, base, args.output_dir / args.mother_name, include_section_titles=True)
    for name in ORDER:
        if name in sections:
            build_docx(name, [(name, sections[name])], base, args.output_dir / f"{name}.docx", include_section_titles=False)
    if args.keep_md:
        shutil.copyfile(input_path, args.output_dir / "技术交底书.md")
    if missing:
        print("WARN missing sections: " + ", ".join(missing))
    print("WROTE " + str(args.output_dir))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
