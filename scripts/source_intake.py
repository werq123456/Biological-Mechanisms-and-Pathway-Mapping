#!/usr/bin/env python3
"""Universal Biological Source Intake & PDF Panel Cropper.

Single-command evidence inspector for biological mechanism & pathway work orders:
- Hashes (SHA-256) every real input file under --input-dir
- Extracts page-indexed text and figure/table captions from PDFs (no slow table scans)
- Renders optional low-DPI overview PNGs of PDF pages for visual verification
- Summarizes CSV/TSV/XLSX sheets, columns, row counts, and sample values
- Inventories supplied SVG files (dimensions, viewBox, text labels, element IDs)
- Reports available SVG-to-PDF/PNG renderers (inkscape, rsvg-convert, cairosvg, pymupdf)
- Also provides `crop` subcommand for high-DPI inspection of specific PDF figure panels/legends.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
from pathlib import Path
import re
import shutil
import sys
import xml.etree.ElementTree as ET

try:
    import pymupdf as fitz
except ImportError:
    try:
        import fitz
    except ImportError:
        fitz = None

CAPTION_RE = re.compile(
    r"^(?:Fig(?:ure|\.)?\s*\d+[A-Za-z]?|Extended\s+Data\s+Fig(?:ure|\.)?\s*\d+|"
    r"Supplementary\s+Fig(?:ure|\.)?\s*\d+|Table\s*\d+|Scheme\s*\d+)\b[^\n]*",
    re.IGNORECASE | re.MULTILINE,
)


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def detect_renderers() -> dict:
    available = {}
    for tool in ("inkscape", "rsvg-convert", "gs"):
        exe = shutil.which(tool)
        available[tool] = exe or None
    try:
        import cairosvg
        available["cairosvg"] = getattr(cairosvg, "__version__", "installed")
    except Exception:
        available["cairosvg"] = None
    available["pymupdf"] = getattr(fitz, "VersionBind", "installed") if fitz is not None else None
    return available


def inspect_pdf(pdf_path: Path, work_dir: Path, max_pages: int, render_pages: bool, dpi: int) -> dict:
    if fitz is None:
        return {"file": str(pdf_path), "error": "PyMuPDF (fitz) not installed"}
    out: dict = {
        "file": str(pdf_path),
        "sha256": sha256_file(pdf_path),
        "pages": [],
        "detected_captions": [],
    }
    text_dir = work_dir / "pdf_text"
    text_dir.mkdir(parents=True, exist_ok=True)
    img_dir = work_dir / "pdf_pages"
    if render_pages:
        img_dir.mkdir(parents=True, exist_ok=True)

    full_text_chunks = []
    with fitz.open(str(pdf_path)) as doc:
        out["page_count"] = len(doc)
        out["metadata"] = doc.metadata
        limit = min(len(doc), max_pages)
        for idx in range(limit):
            page = doc[idx]
            pno = idx + 1
            txt = page.get_text("text", sort=True)
            caps = [m.group(0).strip()[:220] for m in CAPTION_RE.finditer(txt)]
            for cap in caps:
                out["detected_captions"].append({"page": pno, "caption_head": cap})
            page_rec = {
                "page": pno,
                "printed_label": page.get_label(),
                "width_pt": round(page.rect.width, 2),
                "height_pt": round(page.rect.height, 2),
                "char_count": len(txt),
                "status": "selectable_text" if txt.strip() else "needs_visual_or_ocr",
                "captions_found": len(caps),
            }
            if render_pages:
                png_path = img_dir / f"{pdf_path.stem}_p{pno:02d}.png"
                pix = page.get_pixmap(dpi=dpi, alpha=False)
                pix.save(str(png_path))
                page_rec["preview_png"] = str(png_path)
            out["pages"].append(page_rec)
            full_text_chunks.append(f"===== PAGE {pno} ({pdf_path.name}) =====\n{txt.strip()}\n")
    text_out = text_dir / f"{pdf_path.stem}.txt"
    text_out.write_text("\n".join(full_text_chunks), encoding="utf-8")
    out["extracted_text_file"] = str(text_out)
    return out


def inspect_delimited(path: Path) -> dict:
    delim = "\t" if path.suffix.lower() == ".tsv" else ","
    raw = path.read_text(encoding="utf-8-sig", errors="replace")
    reader = list(csv.reader(raw.splitlines(), delimiter=delim))
    headers = reader[0] if reader else []
    data_rows = reader[1:] if len(reader) > 1 else []
    return {
        "file": str(path),
        "sha256": sha256_file(path),
        "format": path.suffix.lower().lstrip("."),
        "columns": headers,
        "row_count": len(data_rows),
        "sample_rows": data_rows[:5],
    }


def inspect_xlsx(path: Path) -> dict:
    info: dict = {"file": str(path), "sha256": sha256_file(path), "format": "xlsx", "sheets": []}
    try:
        import openpyxl
        wb = openpyxl.load_workbook(str(path), read_only=True, data_only=True)
        for name in wb.sheetnames:
            ws = wb[name]
            rows = []
            total = 0
            for r in ws.iter_rows(values_only=True):
                total += 1
                if len(rows) < 6:
                    rows.append(["" if v is None else str(v) for v in r])
            info["sheets"].append({
                "name": name,
                "row_count": max(0, total - 1),
                "columns": rows[0] if rows else [],
                "sample_rows": rows[1:6],
            })
        wb.close()
    except Exception as err:
        info["error"] = str(err)
    return info


def inspect_svg_quick(path: Path) -> dict:
    info: dict = {"file": str(path), "sha256": sha256_file(path), "format": "svg"}
    try:
        root = ET.fromstring(path.read_bytes())
        info["width"] = root.get("width")
        info["height"] = root.get("height")
        info["viewBox"] = root.get("viewBox")
        ids = []
        texts = []
        for elem in root.iter():
            eid = elem.get("id")
            if eid:
                ids.append(eid)
            tag = elem.tag.rsplit("}", 1)[-1]
            if tag in ("text", "tspan"):
                t = "".join(elem.itertext()).strip()
                if t and len(texts) < 60:
                    texts.append({"id": eid, "text": t})
        info["id_count"] = len(ids)
        info["sample_ids"] = ids[:40]
        info["sample_texts"] = texts
    except Exception as err:
        info["error"] = str(err)
    return info


def cmd_inspect(args: argparse.Namespace) -> int:
    in_dir = args.input_dir.resolve()
    work_dir = args.work_dir.resolve()
    work_dir.mkdir(parents=True, exist_ok=True)
    if not in_dir.is_dir():
        sys.stderr.write(f"source_intake: input directory not found: {in_dir}\n")
        return 1

    report: dict = {
        "input_dir": str(in_dir),
        "work_dir": str(work_dir),
        "renderers": detect_renderers(),
        "source_hashes": {},
        "case_json": None,
        "pdfs": [],
        "tables": [],
        "svgs": [],
        "text_files": [],
        "images": [],
        "other_files": [],
    }

    for p in sorted(in_dir.rglob("*")):
        if not p.is_file():
            continue
        rel = str(p.relative_to(in_dir))
        report["source_hashes"][rel] = sha256_file(p)
        ext = p.suffix.lower()
        if p.name == "case.json":
            try:
                report["case_json"] = json.loads(p.read_text(encoding="utf-8-sig"))
            except Exception as err:
                report["case_json"] = {"error": str(err)}
        elif ext == ".pdf":
            report["pdfs"].append(inspect_pdf(p, work_dir, args.max_pdf_pages, args.render_pages, args.render_dpi))
        elif ext in (".csv", ".tsv"):
            report["tables"].append(inspect_delimited(p))
        elif ext in (".xlsx", ".xlsm"):
            report["tables"].append(inspect_xlsx(p))
        elif ext == ".svg":
            report["svgs"].append(inspect_svg_quick(p))
        elif ext in (".md", ".txt", ".json", ".yaml", ".yml"):
            txt = p.read_text(encoding="utf-8-sig", errors="replace")
            report["text_files"].append({
                "file": str(p),
                "relative": rel,
                "chars": len(txt),
                "preview": txt[:600],
            })
        elif ext in (".png", ".jpg", ".jpeg", ".tif", ".tiff"):
            report["images"].append({"file": str(p), "relative": rel, "bytes": p.stat().st_size})
        else:
            report["other_files"].append({"file": str(p), "relative": rel, "bytes": p.stat().st_size})

    out_path = work_dir / "intake_report.json"
    out_path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "report": str(out_path),
        "files_hashed": len(report["source_hashes"]),
        "pdfs": len(report["pdfs"]),
        "tables": len(report["tables"]),
        "svgs": len(report["svgs"]),
        "text_files": len(report["text_files"]),
        "renderers": report["renderers"],
    }, ensure_ascii=False, indent=2))
    return 0


def cmd_crop(args: argparse.Namespace) -> int:
    if fitz is None:
        sys.stderr.write("source_intake crop: PyMuPDF (fitz) is required\n")
        return 1
    with fitz.open(str(args.pdf)) as doc:
        if not 1 <= args.page <= len(doc):
            sys.stderr.write(f"source_intake crop: page {args.page} out of range 1..{len(doc)}\n")
            return 1
        page = doc[args.page - 1]
        rect = fitz.Rect(args.rect)
        if not rect.is_valid or rect.is_empty:
            sys.stderr.write(f"source_intake crop: invalid rect {args.rect}\n")
            return 1
        rect = rect & page.rect
        pix = page.get_pixmap(dpi=args.dpi, clip=rect, alpha=False)
        args.png.parent.mkdir(parents=True, exist_ok=True)
        pix.save(str(args.png))
        receipt = {
            "source_pdf": str(args.pdf),
            "source_sha256": sha256_file(args.pdf),
            "page": args.page,
            "rect_pt": [round(rect.x0, 2), round(rect.y0, 2), round(rect.x1, 2), round(rect.y1, 2)],
            "dpi": args.dpi,
            "output_png": str(args.png),
            "output_sha256": sha256_file(args.png),
            "pixel_size": [pix.width, pix.height],
        }
        if args.report:
            args.report.parent.mkdir(parents=True, exist_ok=True)
            args.report.write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(json.dumps(receipt, ensure_ascii=False, indent=2))
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    sub = ap.add_subparsers(dest="command", required=True)

    p_ins = sub.add_parser("inspect", help="Inspect all input files under --input-dir.")
    p_ins.add_argument("--input-dir", type=Path, required=True)
    p_ins.add_argument("--work-dir", type=Path, required=True)
    p_ins.add_argument("--max-pdf-pages", type=int, default=40)
    p_ins.add_argument("--render-pages", action="store_true", help="Also render low-DPI PNG overviews of PDF pages.")
    p_ins.add_argument("--render-dpi", type=int, default=120)

    p_crop = sub.add_parser("crop", help="Crop a high-DPI region from a PDF page for inspection.")
    p_crop.add_argument("pdf", type=Path)
    p_crop.add_argument("png", type=Path)
    p_crop.add_argument("--page", type=int, required=True)
    p_crop.add_argument("--rect", type=float, nargs=4, required=True, metavar=("X0", "Y0", "X1", "Y1"))
    p_crop.add_argument("--dpi", type=int, default=240)
    p_crop.add_argument("--report", type=Path, default=None)

    args = ap.parse_args()
    return cmd_inspect(args) if args.command == "inspect" else cmd_crop(args)


if __name__ == "__main__":
    sys.exit(main())
