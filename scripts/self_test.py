#!/usr/bin/env python3
"""Offline End-to-End Self-Test Suite for biological-mechanism-pathway-mapping.

Verifies all 5 core capabilities offline on synthetic biological fixtures:
  1. Single-command source intake (source_intake.py inspect)
  2. Multi-compartment pure-vector pathway SVG (membrane bilayer, nuclear envelope, PTM badges,
     complex subunit pills, italicized gene, blunt T-bar negative feedback, uncertain branch,
     node_color log2FC colorbar, edge_width scale) + 1-page PDF/PNG render (diagram.py + artifact.py)
  3. Source-table quantitative bar chart with asymmetric error bars & row-level svg_id (chart.py)
  4. Source-preserving surgical SVG batch edit (text + attr) verified by canonical XML reversion
     + Multi-panel A+B editable vector composition + render (artifact.py edit-batch & compose)
  5. Dynamic result.json contract check (build_result.py) + Harbor submission constraint check.
"""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = ROOT / "scripts"
EXAMPLES = ROOT / "examples"


def run(cmd: list[str], expect_ok: bool = True) -> subprocess.CompletedProcess:
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if expect_ok and proc.returncode != 0:
        raise RuntimeError(
            f"Command failed (rc={proc.returncode}): {' '.join(cmd)}\n"
            f"STDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}"
        )
    if (not expect_ok) and proc.returncode == 0:
        raise RuntimeError(f"Expected failure but succeeded: {' '.join(cmd)}\nSTDOUT:\n{proc.stdout}")
    return proc


def check_package_constraints() -> dict:
    files = []
    bad_ext = {".pptx", ".potx", ".pdf", ".png", ".jpg", ".jpeg", ".gif", ".zip", ".pyc", ".xlsx", ".docx"}
    total_bytes = 0
    for p in ROOT.rglob("*"):
        if ".git" in p.parts or "__pycache__" in p.parts:
            continue
        if p.is_symlink():
            raise RuntimeError(f"Symlink forbidden: {p}")
        if p.is_file():
            if p.name.startswith("."):
                continue
            size = p.stat().st_size
            if size > 500 * 1024:
                raise RuntimeError(f"File exceeds 500 KB: {p} ({size} B)")
            if p.suffix.lower() in bad_ext:
                raise RuntimeError(f"Binary file forbidden in skill package: {p}")
            p.read_text(encoding="utf-8")
            total_bytes += size
            files.append(str(p.relative_to(ROOT)))
    if len(files) > 50:
        raise RuntimeError(f"Too many files: {len(files)} > 50")
    if total_bytes > 2 * 1024 * 1024:
        raise RuntimeError(f"Total size > 2 MB: {total_bytes}")
    for req in ("SKILL.md", "SUBMISSION.md", "GITHUB_URL.txt", "README.md"):
        if req not in files:
            raise RuntimeError(f"Missing required root file: {req}")
    return {"ok": True, "file_count": len(files), "total_bytes": total_bytes}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--save-preview-dir", type=Path, default=None,
                    help="Optional directory to save rendered pathway & multi-panel PNGs for visual audit.")
    args = ap.parse_args()

    summary: dict = {}
    with tempfile.TemporaryDirectory(prefix="ch3-selftest-") as tmp:
        work = Path(tmp)
        inp = work / "input"
        inp.mkdir()
        shutil.copy2(EXAMPLES / "input_brief.md", inp / "input_brief.md")
        shutil.copy2(EXAMPLES / "assay_data.csv", inp / "assay_data.csv")
        shutil.copy2(EXAMPLES / "pathway_spec.json", inp / "pathway_spec.json")

        # 1. Source intake
        intake_dir = work / "intake"
        run([sys.executable, "-B", str(SCRIPTS / "source_intake.py"),
             "inspect", "--input-dir", str(inp), "--work-dir", str(intake_dir)])
        intake_rep = json.loads((intake_dir / "intake_report.json").read_text(encoding="utf-8"))
        assert (intake_dir / "intake_summary.md").is_file(), "Expected intake_summary.md"
        assert len(intake_rep["source_hashes"]) == 3
        assert len(intake_rep["tables"]) == 1
        summary["1_source_intake"] = {
            "status": "PASS",
            "summary_md_created": True,
            "files_hashed": len(intake_rep["source_hashes"]),
            "tables_detected": len(intake_rep["tables"]),
        }

        # 2. Pure-vector biological pathway SVG + inventory + PDF/PNG render
        pathway_svg = work / "panel_a_pathway.svg"
        ledger_json = work / "evidence_ledger.json"
        run([sys.executable, "-B", str(SCRIPTS / "diagram.py"),
             str(EXAMPLES / "pathway_spec.json"), str(pathway_svg),
             "--report", str(ledger_json)])
        ledger = json.loads(ledger_json.read_text(encoding="utf-8"))
        assert len(ledger["elements"]["nodes"]) == 8
        assert len(ledger["elements"]["interactions"]) == 8

        inv_json = work / "pathway_inv.json"
        run([sys.executable, "-B", str(SCRIPTS / "artifact.py"),
             "inspect", str(pathway_svg), "--report", str(inv_json)])
        inv = json.loads(inv_json.read_text(encoding="utf-8"))
        assert inv["filter_elements"] == 0, "SVG must contain ZERO <filter> elements!"
        assert inv["duplicate_ids"] == []
        assert inv["unresolved_fragment_ids"] == []

        pathway_render_json = work / "pathway_render.json"
        run([sys.executable, "-B", str(SCRIPTS / "artifact.py"),
             "render", str(pathway_svg), str(work / "panel_a_pathway"),
             "--dpi", "200",
             "--expect-text", "STAT3",
             "--expect-text", "SOCS3",
             "--expect-text", "Expression log2FC",
             "--report", str(pathway_render_json)])
        pr = json.loads(pathway_render_json.read_text(encoding="utf-8"))
        assert pr["verdict"] == "PASS", f"Pathway render verdict was not PASS: {pr}"
        summary["2_pathway_svg_and_render"] = {
            "status": "PASS",
            "nodes": len(ledger["elements"]["nodes"]),
            "interactions": len(ledger["elements"]["interactions"]),
            "layout_warnings": ledger["layout_warnings"],
            "filter_elements": inv["filter_elements"],
            "renderer": pr["renderer"],
            "pixel_size": pr["pixel_size"],
            "verdict": pr["verdict"],
        }

        # 3. Source-table quantitative bar chart + render
        chart_svg = work / "panel_b_chart.svg"
        chart_rep_json = work / "chart_report.json"
        run([sys.executable, "-B", str(SCRIPTS / "chart.py"),
             str(EXAMPLES / "assay_data.csv"), str(chart_svg),
             "--report", str(chart_rep_json),
             "--kind", "bar", "--x", "condition", "--x-type", "category",
             "--y", "socs3_mrna_fold", "--series", "genotype",
             "--lower", "ci_low", "--upper", "ci_high",
             "--title", "SOCS3 mRNA Induction (qPCR, n=4)",
             "--xlabel", "Stimulation Condition",
             "--ylabel", "Relative mRNA (fold vs. Ctrl)"])
        chart_rep = json.loads(chart_rep_json.read_text(encoding="utf-8"))
        assert len(chart_rep["rows"]) == 6
        assert all(r["svg_id"].startswith("row-") for r in chart_rep["rows"])

        chart_render_json = work / "chart_render.json"
        run([sys.executable, "-B", str(SCRIPTS / "artifact.py"),
             "render", str(chart_svg), str(work / "panel_b_chart"),
             "--dpi", "200",
             "--expect-text", "SOCS3",
             "--report", str(chart_render_json)])
        cr = json.loads(chart_render_json.read_text(encoding="utf-8"))
        assert cr["verdict"] == "PASS"
        summary["3_source_chart"] = {
            "status": "PASS",
            "rows_plotted": len(chart_rep["rows"]),
            "renderer": cr["renderer"],
            "verdict": cr["verdict"],
        }

        # 4. Source-preserving surgical SVG edit (batch: text + attr) + Multi-panel A+B compose & render
        edits_file = work / "edits.json"
        edits_file.write_text(json.dumps({
            "edits": [
                {"op": "text", "id": "node-il6", "before": "IL-6", "after": "Human IL-6"},
                {"op": "attr", "id": "node-il6", "attr": "data-reviewed", "after": "verified"},
            ]
        }, indent=2), encoding="utf-8")
        edited_svg = work / "panel_a_edited.svg"
        edit_rep_json = work / "edit_report.json"
        run([sys.executable, "-B", str(SCRIPTS / "artifact.py"),
             "edit-batch", str(pathway_svg), str(edits_file), str(edited_svg),
             "--report", str(edit_rep_json)])
        er = json.loads(edit_rep_json.read_text(encoding="utf-8"))
        assert er["other_xml_changes"] is False
        assert er["edit_count"] == 2

        composed_svg = work / "figure_multipanel.svg"
        compose_rep_json = work / "compose_report.json"
        run([sys.executable, "-B", str(SCRIPTS / "artifact.py"),
             "compose",
             "--panel", f"A={edited_svg}",
             "--panel", f"B={chart_svg}",
             "--cols", "2",
             "--title", "Cytokine-Induced JAK-STAT3 / SOCS3 Feedback Circuit",
             "--out", str(composed_svg),
             "--report", str(compose_rep_json)])
        comp_inv_json = work / "composed_inv.json"
        run([sys.executable, "-B", str(SCRIPTS / "artifact.py"),
             "inspect", str(composed_svg), "--report", str(comp_inv_json)])
        comp_inv = json.loads(comp_inv_json.read_text(encoding="utf-8"))
        assert comp_inv["duplicate_ids"] == [], f"ID collision in composed SVG: {comp_inv['duplicate_ids']}"

        comp_render_json = work / "composed_render.json"
        run([sys.executable, "-B", str(SCRIPTS / "artifact.py"),
             "render", str(composed_svg), str(work / "figure_multipanel"),
             "--dpi", "200",
             "--expect-text", "Human IL-6",
             "--expect-text", "STAT3",
             "--report", str(comp_render_json)])
        cmpr = json.loads(comp_render_json.read_text(encoding="utf-8"))
        assert cmpr["verdict"] == "PASS"
        summary["4_edit_and_multipanel_compose"] = {
            "status": "PASS",
            "edit_other_xml_changes": er["other_xml_changes"],
            "composed_duplicate_ids": len(comp_inv["duplicate_ids"]),
            "composed_pixel_size": cmpr["pixel_size"],
            "verdict": cmpr["verdict"],
        }

        # 5. Dynamic result.json contract assembly
        case_json = work / "case.json"
        case_json.write_text(json.dumps({
            "case_id": "synthetic-ch3-bio-case",
            "output_contract": [
                "editable_svg", "rendered_pdf", "rendered_png",
                "evidence_map", "change_records", "render_report", "uncertainties"
            ],
        }), encoding="utf-8")
        res_json = work / "result.json"
        run([sys.executable, "-B", str(SCRIPTS / "build_result.py"),
             "--case-json", str(case_json),
             "--svg", str(composed_svg),
             "--diagram-report", str(ledger_json),
             "--render-report", str(comp_render_json),
             "--chart-report", str(chart_rep_json),
             "--edit-report", str(edit_rep_json),
             "--intake-json", str(intake_dir / "intake_report.json"),
             "--out", str(res_json)])
        res_data = json.loads(res_json.read_text(encoding="utf-8"))
        assert res_data["contract_check"]["all_verified"] is True
        src = json.loads(ledger_json.read_text(encoding="utf-8"))
        assert len(src["source_checks"]["cells"]) == 8
        assert res_data["mechanism_summary"]["entities_total"] == len(src["elements"]["nodes"]) > 0
        assert res_data["mechanism_summary"]["interactions_total"] == len(src["elements"]["interactions"]) > 0
        summary["5_contract_and_packaging"] = {
            "status": "PASS",
            "case_id": res_data["case_id"],
            "contract_all_verified": True,
        }

        if args.save_preview_dir:
            args.save_preview_dir.mkdir(parents=True, exist_ok=True)
            shutil.copy2(work / "panel_a_pathway.png", args.save_preview_dir / "panel_a_pathway.png")
            shutil.copy2(work / "figure_multipanel.png", args.save_preview_dir / "figure_multipanel.png")

    summary["package_constraints"] = check_package_constraints()
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
