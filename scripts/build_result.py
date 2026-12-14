#!/usr/bin/env python3
"""Dynamic Output Contract Assembler for Biological Mechanism & Pathway Figures.

Reads /input/case.json to preserve exact case_id and every output_contract key,
verifies editable vector SVG(s), rendered PDF/PNG exports, element/interaction
evidence ledger, chart data reports, surgical edit reports, and honest uncertainties,
and writes /app/output/result.json.
"""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import sys
from typing import Any


def load_json(path_str: str | None) -> dict | None:
    if not path_str:
        return None
    p = Path(path_str)
    if not p.is_file():
        return None
    return json.loads(p.read_text(encoding="utf-8-sig"))


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def extract_contract_keys(output_contract: Any) -> list[str]:
    if isinstance(output_contract, list):
        return [str(k) for k in output_contract if isinstance(k, str)]
    if isinstance(output_contract, dict):
        if isinstance(output_contract.get("required"), list):
            return [str(k) for k in output_contract["required"]]
        if isinstance(output_contract.get("fields"), list):
            out = []
            for item in output_contract["fields"]:
                if isinstance(item, str):
                    out.append(item)
                elif isinstance(item, dict) and item.get("name"):
                    out.append(str(item["name"]))
            return out
        if isinstance(output_contract.get("properties"), dict):
            return [str(k) for k in output_contract["properties"].keys()]
        return [str(k) for k in output_contract.keys() if k not in ("description", "notes", "format", "type")]
    return []


def verify_files(paths: list[str]) -> tuple[list[dict], list[str]]:
    ok, missing = [], []
    seen = set()
    for raw in paths:
        if not raw or raw in seen:
            continue
        seen.add(raw)
        p = Path(raw)
        if p.is_file() and p.stat().st_size > 0:
            ok.append({
                "path": str(p),
                "filename": p.name,
                "format": p.suffix.lower().lstrip("."),
                "size_bytes": p.stat().st_size,
                "sha256": sha256_file(p),
                "exists": True,
            })
        else:
            missing.append(raw)
    return ok, missing


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--case-json", default="/input/case.json")
    ap.add_argument("--case-id", default=None)
    ap.add_argument("--status", default="completed", choices=["completed", "partial", "blocked", "failed"])
    ap.add_argument("--summary", default="")
    ap.add_argument("--svg", action="append", default=[], help="Editable SVG deliverable path (repeatable).")
    ap.add_argument("--pdf", action="append", default=[], help="Rendered PDF export path (repeatable).")
    ap.add_argument("--png", action="append", default=[], help="Rendered PNG export path (repeatable).")
    ap.add_argument("--diagram-report", action="append", default=[], help="diagram.py evidence JSON report (repeatable).")
    ap.add_argument("--render-report", action="append", default=[], help="artifact.py render JSON report (repeatable).")
    ap.add_argument("--chart-report", action="append", default=[], help="chart.py provenance JSON report (repeatable).")
    ap.add_argument("--edit-report", action="append", default=[], help="artifact.py edit JSON report (repeatable).")
    ap.add_argument("--intake-json", default=None, help="source_intake.py intake_report.json.")
    ap.add_argument("--uncertainty", action="append", default=[], help="Honest uncertainty/limitation string (repeatable).")
    ap.add_argument("--extra-fields", default=None, help="Optional JSON file for custom contract fields.")
    ap.add_argument("--strict-contract", action="store_true", help="Exit 1 if any custom output_contract key is unmatched.")
    ap.add_argument("--out", default="/app/output/result.json")
    args = ap.parse_args()

    case_data = load_json(args.case_json) or {}
    case_id = args.case_id or case_data.get("case_id") or case_data.get("id") or "unknown_case"
    intake_data = load_json(args.intake_json)
    extra_data = load_json(args.extra_fields) or {}

    diag_reports = [d for p in args.diagram_report if (d := load_json(p))]
    render_reports = [r for p in args.render_report if (r := load_json(p))]
    chart_reports = [c for p in args.chart_report if (c := load_json(p))]
    edit_reports = [e for p in args.edit_report if (e := load_json(p))]

    svgs = list(args.svg)
    pdfs = list(args.pdf)
    pngs = list(args.png)
    for d in diag_reports:
        if d.get("export") and d["export"] not in render_reports:
            render_reports.append(d["export"])
    invalid = []
    for name in ("diagram_report", "render_report", "chart_report", "edit_report"):
        for path in getattr(args, name):
            if not load_json(path):
                invalid.append(f"Missing or empty report: {path}")
    if args.strict_contract and not case_data and not args.case_id:
        invalid.append("Supply an actual case file or case ID")
    for r in render_reports:
        if r.get("verdict") == "FAIL":
            invalid.append("Renderer reported failure")
        for name, digest in (("source_svg","source_sha256"), ("pdf","pdf_sha256"), ("png","png_sha256")):
            if r.get(name) and r.get(digest):
                p = Path(r[name])
                if p.is_file() and sha256_file(p) != r[digest]:
                    invalid.append(f"File changed since rendering: {p}")
        if r.get("source_svg") and r["source_svg"] not in svgs:
            svgs.append(r["source_svg"])
        if r.get("pdf") and r["pdf"] not in pdfs:
            pdfs.append(r["pdf"])
        if r.get("png") and r["png"] not in pngs:
            pngs.append(r["png"])

    editable_ok, editable_missing = verify_files(svgs)
    exports_ok, exports_missing = verify_files(pdfs + pngs)

    if not editable_ok:
        invalid.append("No editable SVG supplied")
    sources = []
    seen_src = set()
    uncertainties: list[Any] = list(args.uncertainty)
    entities_count = 0
    interactions_count = 0
    for dr in diag_reports:
        for w in dr.get("source_checks", {}).get("warnings", []):
            uncertainties.append({"source": "input", "note": w})
        for s in dr.get("sources", []):
            key = (s.get("id"), s.get("file"), s.get("locator"))
            if key not in seen_src:
                seen_src.add(key)
                sources.append(s)
        els = dr.get("elements", {})
        entities_count += len(els.get("nodes", []))
        interactions_count += len(els.get("interactions", []))
        for nd in els.get("nodes", []):
            if nd.get("uncertainty"):
                uncertainties.append({"element": nd["id"], "note": nd["uncertainty"]})
        for ed in els.get("interactions", []):
            if ed.get("uncertainty"):
                uncertainties.append({"element": ed["id"], "note": ed["uncertainty"]})
        for w in dr.get("layout_warnings", []):
            uncertainties.append({"source": "diagram_layout", "note": w})
    for rr in render_reports:
        for w in rr.get("warnings", []):
            uncertainties.append({"source": "render", "note": w})
    if editable_missing or exports_missing:
        uncertainties.append({
            "source": "artifact_check",
            "note": f"Missing artifacts: editable={editable_missing}, exports={exports_missing}",
        })

    eff_status = args.status
    if (editable_missing or exports_missing) and eff_status == "completed":
        eff_status = "partial"

    primary_svg = svgs[0] if svgs else None
    primary_pdf = pdfs[0] if pdfs else None
    primary_png = pngs[0] if pngs else None

    result: dict[str, Any] = {
        "case_id": case_id,
        "status": eff_status,
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "summary": args.summary or f"Biological mechanism/pathway figure deliverable for {case_id} ({len(editable_ok)} SVG, {len(exports_ok)} PDF/PNG exports).",
        "editable_svg": primary_svg,
        "editable_sources": editable_ok,
        "rendered_pdf": primary_pdf,
        "rendered_png": primary_png,
        "exports": exports_ok,
        "source_hashes": intake_data.get("source_hashes", {}) if intake_data else {},
        "sources": sources,
        "mechanism_summary": {
            "diagram_reports": args.diagram_report,
            "entities_total": entities_count,
            "interactions_total": interactions_count,
            "chart_reports": args.chart_report,
        },
        "render_checks": [
            {
                "source_svg": rr.get("source_svg"),
                "pdf": rr.get("pdf"),
                "png": rr.get("png"),
                "renderer": rr.get("renderer"),
                "effective_dpi": rr.get("effective_dpi"),
                "pixel_size": rr.get("pixel_size"),
                "verdict": rr.get("verdict"),
            }
            for rr in render_reports
        ],
        "change_records": edit_reports,
        "uncertainties": uncertainties,
    }
    for k, v in extra_data.items():
        result[k] = v

    contract_keys = extract_contract_keys(case_data.get("output_contract"))
    alias_map = {
        "svg": primary_svg,
        "source_svg": primary_svg,
        "figure_svg": primary_svg,
        "vector_source": primary_svg,
        "editable_vector": primary_svg,
        "editable_file": primary_svg,
        "editable_files": [e["path"] for e in editable_ok],
        "figure_files": [e["path"] for e in editable_ok] + [e["path"] for e in exports_ok],
        "output_files": [e["path"] for e in editable_ok] + [e["path"] for e in exports_ok],
        "pdf": primary_pdf,
        "figure_pdf": primary_pdf,
        "png": primary_png,
        "figure_png": primary_png,
        "export_files": [e["path"] for e in exports_ok],
        "rendered_previews": [e["path"] for e in exports_ok if e["format"] == "png"],
        "evidence_map": args.diagram_report,
        "evidence_ledger": args.diagram_report,
        "ledger": args.diagram_report,
        "provenance": sources,
        "change_record": edit_reports,
        "edits": edit_reports,
        "render_report": result["render_checks"],
        "export_report": result["render_checks"],
        "uncertainty": uncertainties,
        "limitations": uncertainties,
    }
    missing_keys = []
    for ck in contract_keys:
        if ck not in result:
            if ck in alias_map:
                result[ck] = alias_map[ck]
            else:
                missing_keys.append(ck)

    for key in contract_keys:
        if key in result and (result[key] is None or result[key] == "" or
                             (key in alias_map and key not in extra_data and result[key] == []
                              and key not in {"uncertainty", "limitations"})):
            missing_keys.append(key)
    if (invalid or missing_keys) and eff_status == "completed":
        result["status"] = eff_status = "partial"
    result["contract_check"] = {
        "verification_errors": invalid,
        "declared_contract_keys": contract_keys,
        "missing_contract_keys": missing_keys,
        "missing_artifacts": editable_missing + exports_missing,
        "all_verified": (not invalid) and (not missing_keys) and (not editable_missing) and (not exports_missing),
    }

    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "status": eff_status,
        "case_id": case_id,
        "out": str(out_path),
        "contract_check": result["contract_check"],
    }, ensure_ascii=False, indent=2))
    if editable_missing:
        return 1
    if args.strict_contract and (invalid or missing_keys or exports_missing):
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
