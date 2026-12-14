# Biological Mechanism & Pathway Mapping (`biological-mechanism-pathway-mapping`)

[View the synthetic SVG](examples/pathway.svg) · [Inspect its inputs](examples/pathway_spec.json) · [Source mapping](references/graph_schema.md#optional-table-binding-and-export)

```bash
python scripts/diagram.py examples/pathway_spec.json preview.svg --report preview.json --export --dpi 300
```

The example reads the adjacent synthetic source tables. Keep them together. Check source_checks.cells for row provenance and export for PDF/PNG verification. Re-run after changing an input. A conflicting link must be resolved against its source.


A pure-vector, evidence-grounded biological mechanism and signaling pathway authoring, source-preserving SVG editing, source-table charting, and multi-panel composition Skill.

## Key Capabilities

1. **Fast Evidence Intake (`scripts/source_intake.py`)**: Computes SHA-256 hashes for all `/input` assets, writes concise `intake_summary.md` + `intake_report.json`, extracts page-indexed PDF text with figure/table caption detection, renders targeted PDF pages (`render-page`) or high-DPI panel crops (`crop`), summarizes CSV/TSV/XLSX tables, inventories existing `.svg` files, and reports available vector renderers.
2. **Dual-Track Pure-Vector Biological Drawing (`references/native_svg_patterns.md` + `scripts/diagram.py`)**: Supports direct publication-grade native layered pure-vector SVG authoring for complex multi-organelle mechanisms (curved bilayers, receptors, mitochondria cristae, promoters, PTM badges, blunt T-bars) alongside `scripts/diagram.py` for clean structured signaling maps—both enforcing **zero `<filter>` / `<feDropShadow>`**, zero label truncation, Inkscape named layers, and self-consistent data colorbars/legends.
3. **Source-Preserving SVG Editing, Multi-Panel Composition & Vector Export (`scripts/artifact.py`)**:
   - `inspect`: full SVG layer, text, ID, font, and asset audit.
   - `edit-text` / `edit-attr` / `edit-batch`: surgical edits verified via canonical XML (`c14n`) round-trip reversion (`other_xml_changes: false`).
   - `compose`: combines 2+ editable SVGs into a layered multi-panel vector figure (`A`, `B`, ...) with collision-safe ID/URL prefixing.
   - `render`: exports verified 1-page vector PDF + RGB PNG via `inkscape` -> `rsvg-convert` -> `cairosvg` -> `pymupdf`.
4. **Source-Table Editable Charts (`scripts/chart.py`)**: Plots CSV/TSV tables with Okabe-Ito colorblind-safe styling, exact error intervals, editable SVG text (`svg.fonttype = 'none'`), and row-level `svg_id` provenance (`row-<line>`).
5. **Dynamic Contract Packaging (`scripts/build_result.py`)**: Populates `/app/output/result.json` covering every `/input/case.json` `output_contract` key, verified SHA-256 artifact records, and honest uncertainties.

## Dependencies

```bash
pip install -r requirements.txt
```

`scripts/diagram.py` runs on Python 3.9+ standard library alone; `artifact.py`, `source_intake.py`, and `chart.py` use `lxml`, `PyMuPDF`, `Pillow`, `matplotlib`, and `openpyxl`. Optional system renderers (`inkscape`, `rsvg-convert`, `cairosvg`) are automatically preferred when installed.

## Offline Verification (`scripts/self_test.py`)

```bash
python scripts/self_test.py
```

Pass `--save-preview-dir /tmp/bio_preview` to export rendered pathway and multi-panel PNGs for visual inspection.
