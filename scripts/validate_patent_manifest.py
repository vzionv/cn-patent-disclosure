#!/usr/bin/env python3
"""Validate patent_manifest.json consistency for Chinese patent drafting projects."""
from __future__ import annotations

import argparse
import json
import re
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

try:
    from docx import Document
except Exception:  # pragma: no cover - optional at import time
    Document = None  # type: ignore


@dataclass
class Issue:
    severity: str
    path: str
    message: str


RE_LABEL = re.compile(r"^(?:\d{2,4}|S\d{3,5})$")
RE_FIG_NUM = re.compile(r"^图(\d+)$")


def load_manifest(path: Path) -> dict[str, Any]:
    text = path.read_text(encoding="utf-8")
    if path.suffix.lower() in {".yaml", ".yml"}:
        try:
            import yaml  # type: ignore
        except ImportError as exc:
            raise SystemExit("YAML manifest requires PyYAML; use JSON or install PyYAML.") from exc
        data = yaml.safe_load(text)
    else:
        data = json.loads(text)
    if not isinstance(data, dict):
        raise SystemExit("manifest root must be an object")
    return data


def read_docx_text(path: Path) -> str:
    if Document is None:
        return ""
    try:
        doc = Document(path)
    except Exception:
        return ""
    chunks = [p.text for p in doc.paragraphs]
    for table in doc.tables:
        for row in table.rows:
            chunks.append("\t".join(cell.text for cell in row.cells))
    return "\n".join(chunks)


def read_text_file(path: Path) -> str:
    if path.suffix.lower() == ".docx":
        return read_docx_text(path)
    try:
        return path.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        return path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""


def collect_texts(paths: list[Path], package_dir: Path | None) -> dict[str, str]:
    out: dict[str, str] = {}
    for p in paths:
        if p.is_file():
            out[str(p)] = read_text_file(p)
    if package_dir and package_dir.is_dir():
        for p in sorted(package_dir.rglob("*")):
            if p.suffix.lower() in {".md", ".txt", ".docx"} and p.is_file():
                out[str(p)] = read_text_file(p)
    return out


def text_contains_any(texts: dict[str, str], needle: str) -> bool:
    if not needle:
        return False
    return any(needle in text for text in texts.values())


def norm_list(value: Any) -> list[Any]:
    if value is None:
        return []
    if isinstance(value, list):
        return value
    return [value]


def check_bbox(value: Any) -> bool:
    if value is None:
        return True
    if not isinstance(value, list) or len(value) != 4:
        return False
    return all(isinstance(x, (int, float)) and 0 <= x <= 1 for x in value)


def check_point(value: Any) -> bool:
    if value is None:
        return True
    if not isinstance(value, list) or len(value) != 2:
        return False
    return all(isinstance(x, (int, float)) and 0 <= x <= 1 for x in value)


def validate(manifest: dict[str, Any], base_dir: Path, texts: dict[str, str]) -> dict[str, Any]:
    issues: list[Issue] = []

    def add(sev: str, path: str, msg: str) -> None:
        issues.append(Issue(sev, path, msg))

    title = manifest.get("invention_title")
    if not isinstance(title, str) or not title.strip():
        add("critical", "invention_title", "missing invention title")

    terms = norm_list(manifest.get("terms"))
    term_by_id: dict[str, dict[str, Any]] = {}
    term_name_to_id: dict[str, str] = {}
    for idx, term in enumerate(terms):
        path = f"terms[{idx}]"
        if not isinstance(term, dict):
            add("critical", path, "term must be an object")
            continue
        tid = str(term.get("id", "")).strip()
        name = str(term.get("name", "")).strip()
        if not tid:
            add("critical", path, "term id is missing")
        elif tid in term_by_id:
            add("critical", path, f"duplicate term id: {tid}")
        else:
            term_by_id[tid] = term
        if not name:
            add("critical", path, "term name is missing")
        elif name in term_name_to_id and term_name_to_id[name] != tid:
            add("important", path, f"duplicate term name used by multiple ids: {name}")
        else:
            term_name_to_id[name] = tid
        for alias in norm_list(term.get("forbidden_aliases")):
            alias_s = str(alias).strip()
            if alias_s and text_contains_any(texts, alias_s):
                add("important", path, f"forbidden alias appears in text: {alias_s}")

    claims = norm_list(manifest.get("claims"))
    claim_numbers: list[int] = []
    if not claims:
        add("critical", "claims", "no claims listed")
    for ci, claim in enumerate(claims):
        path = f"claims[{ci}]"
        if not isinstance(claim, dict):
            add("critical", path, "claim must be an object")
            continue
        num = claim.get("number")
        if isinstance(num, int):
            claim_numbers.append(num)
        else:
            add("critical", path, "claim number must be an integer")
        features = norm_list(claim.get("features"))
        if not features:
            add("important", path, "claim has no feature breakdown")
        for fi, feature in enumerate(features):
            fpath = f"{path}.features[{fi}]"
            if not isinstance(feature, dict):
                add("critical", fpath, "feature must be an object")
                continue
            if not str(feature.get("text", "")).strip():
                add("important", fpath, "feature text is missing")
            if not norm_list(feature.get("support")):
                add("critical", fpath, "feature support is missing")
            for tid in norm_list(feature.get("terms")):
                tid_s = str(tid).strip()
                if tid_s and tid_s not in term_by_id:
                    add("important", fpath, f"feature references undefined term id: {tid_s}")
    if claim_numbers:
        expected = list(range(1, len(claim_numbers) + 1))
        if claim_numbers != expected:
            add("important", "claims", f"claim numbers should be consecutive from 1: {claim_numbers}")

    figures = norm_list(manifest.get("figures"))
    if not figures:
        add("important", "figures", "no figures listed")
    fig_nums: list[int] = []
    abstract_candidates = 0
    label_to_name: dict[str, str] = {}
    for fi, fig in enumerate(figures):
        path = f"figures[{fi}]"
        if not isinstance(fig, dict):
            add("critical", path, "figure must be an object")
            continue
        number = str(fig.get("number", "")).strip()
        m = RE_FIG_NUM.match(number)
        if not m:
            add("critical", path, f"figure number must look like 图1: {number or '<missing>'}")
        else:
            fig_nums.append(int(m.group(1)))
            if texts and not text_contains_any(texts, number):
                add("important", path, f"figure number not found in provided texts: {number}")
        if not str(fig.get("title", "")).strip():
            add("important", path, "figure title is missing")
        source = str(fig.get("source", "")).strip()
        if source and not (base_dir / source).exists() and not Path(source).is_absolute():
            add("important", path, f"figure source not found relative to manifest: {source}")
        elif source and Path(source).is_absolute() and not Path(source).exists():
            add("important", path, f"figure source not found: {source}")
        if fig.get("abstract_candidate") is True:
            abstract_candidates += 1

        labels_in_fig: set[str] = set()
        numerals = norm_list(fig.get("numerals"))
        if not numerals:
            add("important", path, "figure has no numerals; confirm whether it is intentional")
        for ni, numeral in enumerate(numerals):
            npath = f"{path}.numerals[{ni}]"
            if not isinstance(numeral, dict):
                add("critical", npath, "numeral must be an object")
                continue
            label = str(numeral.get("label", "")).strip()
            term_id = str(numeral.get("term", "")).strip()
            name = str(numeral.get("name", "")).strip()
            if not label:
                add("critical", npath, "numeral label is missing")
            elif not RE_LABEL.match(label):
                add("important", npath, f"unusual numeral label: {label}")
            elif label in labels_in_fig:
                add("critical", npath, f"duplicate numeral label within figure: {label}")
            labels_in_fig.add(label)
            if term_id and term_id not in term_by_id:
                add("important", npath, f"numeral references undefined term id: {term_id}")
            if term_id and term_id in term_by_id:
                official_name = str(term_by_id[term_id].get("name", "")).strip()
                if name and official_name and name != official_name:
                    add("important", npath, f"numeral name differs from term name: {name} != {official_name}")
                if not name:
                    name = official_name
            if label and name:
                previous = label_to_name.get(label)
                if previous and previous != name:
                    add("critical", npath, f"same numeral label maps to different names: {label}={previous}/{name}")
                label_to_name[label] = name
            if texts and label and not text_contains_any(texts, label):
                add("important", npath, f"numeral label not found in provided texts: {label}")
            if texts and name and not text_contains_any(texts, name):
                add("important", npath, f"numeral name not found in provided texts: {name}")
            if not check_bbox(numeral.get("bbox")):
                add("important", npath, "bbox must be [x,y,w,h] with values in 0..1")
            if not check_point(numeral.get("target")):
                add("important", npath, "target must be [x,y] with values in 0..1")

    if fig_nums:
        expected_figs = list(range(1, len(fig_nums) + 1))
        if fig_nums != expected_figs:
            add("important", "figures", f"figure numbers should be consecutive from 图1: {fig_nums}")
    if figures and abstract_candidates != 1:
        add("important", "figures", f"exactly one abstract_candidate is recommended; current={abstract_candidates}")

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
    ap = argparse.ArgumentParser(description="Validate patent_manifest.json consistency.")
    ap.add_argument("manifest", type=Path)
    ap.add_argument("--text", action="append", type=Path, default=[], help="Markdown/TXT/DOCX text to cross-check. Can be repeated.")
    ap.add_argument("--package-dir", type=Path, default=None, help="Directory containing generated five-piece files or mother draft.")
    ap.add_argument("--json", nargs="?", const="-", default=None, help="Output JSON to stdout or a path.")
    return ap.parse_args()


def main() -> int:
    args = parse_args()
    manifest_path = args.manifest.resolve()
    manifest = load_manifest(manifest_path)
    texts = collect_texts([p.resolve() for p in args.text], args.package_dir.resolve() if args.package_dir else None)
    result = validate(manifest, manifest_path.parent, texts)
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
            print(f"[{issue['severity']}] {issue['path']}: {issue['message']}")
    return 0 if result["status"] == "pass" else 1


if __name__ == "__main__":
    raise SystemExit(main())
