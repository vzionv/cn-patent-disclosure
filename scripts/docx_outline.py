#!/usr/bin/env python3
"""Extract outline, paragraph samples, table count, and image count from DOCX files."""
from __future__ import annotations

import argparse
import json
import zipfile
from pathlib import Path

from docx import Document


def inspect_docx(path: Path, max_paragraphs: int = 120) -> dict:
    doc = Document(path)
    paras = []
    for idx, p in enumerate(doc.paragraphs[:max_paragraphs]):
        text = p.text.strip()
        if text:
            paras.append({"index": idx, "style": p.style.name, "text": text})
    images = 0
    with zipfile.ZipFile(path) as zf:
        images = sum(1 for n in zf.namelist() if n.startswith("word/media/"))
    return {"file": str(path), "paragraphs": paras, "table_count": len(doc.tables), "image_count": images}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("docx", nargs="+", type=Path)
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()
    data = [inspect_docx(p) for p in args.docx]
    if args.json:
        print(json.dumps(data, ensure_ascii=False, indent=2))
    else:
        for item in data:
            print(f"\n--- {item['file']} ---")
            print(f"tables={item['table_count']} images={item['image_count']}")
            for p in item["paragraphs"]:
                print(f"{p['index']:03d} [{p['style']}] {p['text'][:120]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
