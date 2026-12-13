# Biological Mechanism & Pathway Mapping (`biological-mechanism-pathway-mapping`)

A pure-vector, evidence-grounded biological mechanism and signaling pathway authoring, source-preserving SVG editing, source-table charting, and multi-panel composition Skill.

## Key Capabilities

1. **Single-Command Evidence Intake (`scripts/source_intake.py`)**: Computes SHA-256 hashes for all `/input` assets, extracts page-indexed PDF text with figure/table caption detection, crops high-DPI PDF figure panels, summarizes CSV/TSV/XLSX tables, inventories existing `.svg` files, and reports available vector renderers.
2. **Pure-Vector Biological Pathway Builder (`scripts/diagram.py`)**: Renders layered, Inkscape-compatible, 100% pure-vector SVGs (**zero `<filter>` / `<feDropShadow>`**) featuring subcellular compartments (`membrane` lipid bilayer, `nucleus` dashed double envelope), 11 biological entity kinds, gene/species italics, grouped `complex` subunit pills, PTM state badges (`P`, `Ub`, `Ac`, `Me`), zero-truncation box auto-sizing, 12 typed interactions (activation arrows vs. blunt T-bar inhibition, modification diamonds, transport chevrons, undirected/directed binding), automatic parallel/reciprocal edge offset separation, and self-consistent legends (`node_color` diverging/sequential vector colorbar, `edge_width` scale, PTM & interaction keys).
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
