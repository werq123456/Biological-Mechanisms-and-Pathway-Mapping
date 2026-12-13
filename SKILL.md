---
name: biological-mechanism-pathway-mapping
description: Draw, reconstruct, compose, or surgically edit source-grounded biological mechanism and signaling pathway figures plus their linked quantitative data panels. Combines fast evidence intake, publication-grade pure-vector native SVG authoring (curved membranes, organelles, receptors, complexes, PTM badges, blunt T-bar inhibition vs activation arrows, data colorbars), an optional structured graph builder, source-preserving SVG surgical edits, editable source-table charting, and verified vector PDF/PNG exports.
---

# Biological Mechanism & Pathway Mapping (`biological-mechanism-pathway-mapping`)

Deliver **mechanistically accurate, 100% pure-vector, natively editable** biological pathway figures, source-preserving SVG edits, and source-data quantitative panels—backed by element-level evidence ledgers and verified PDF/PNG exports.

## 0. Setup & Non-Negotiable Scientific Rules

```bash
export SKILL_DIR="${SKILL_DIR:-/skills/weekly-skill}"
[ -d "$SKILL_DIR/scripts" ] || export SKILL_DIR="$(cd "$(dirname "${BASH_SOURCE[0]:-$0}")" && pwd)"
mkdir -p /app/work /app/output
```

### Hard Rules
1. **Primary Sources Are Ground Truth**: Read `/input/case.json`, `task.md`, actual PDF pages/figures/captions, CSV/TSV/XLSX tables, and any supplied `.svg`. Never invent entities, modification sites, regulatory signs, expression values, or override primary paper facts with noisy prompt labels.
2. **Strict Biological Semantics**: Preserve species prefixes, aliases, family/member names, and gene (*italic*) vs. protein (upright) conventions. Give distinct states (e.g., cytosolic monomer vs. phosphorylated nuclear dimer) separate stable IDs. Use redundant visual cues for relation type: **activation = filled arrow**, **inhibition = perpendicular blunt T-bar**, **undirected binding = plain line** (directed arrow only if proven), **PTM/modification = diamond + exact site**, **translocation = dashed open arrow crossing a compartment boundary**, **uncertain/putative = dashed border + `?`**.
3. **Rich Native Vector Fidelity (Zero `<filter>` & Zero `...` Truncation)**: Keep all labels as editable `<text>`, never add `<filter>` / `<feDropShadow>` (breaks across `rsvg-convert`/CairoSVG/PyMuPDF), and never truncate biological names or units with `...`. Include a self-consistent key/legend matching every mark, PTM badge, and numeric scale (`log2FC`, p-value, confidence).
4. **Preserve Existing Artwork on Edits**: When asked to edit an existing `.svg`, inspect and surgically edit a copy—preserving unaffected groups, IDs, geometry, transforms, and styles—rather than redrawing from scratch.
5. **Early-Save & Visual Verification**: Deliver editable `.svg`, verified 1-page `.pdf`, 300-DPI `.png`, evidence ledger, and `/app/output/result.json` early, then visually inspect the rendered PNG against the primary paper one entity and edge at a time and refine.

---

## 1. Execution Workflow

### Step 1 — Fast Evidence & Asset Intake (One Command)

```bash
python3 "$SKILL_DIR/scripts/source_intake.py" inspect \
  --input-dir /input --work-dir /app/work
```

Immediately read `/app/work/intake_summary.md` and `/app/work/pdf_text/*.txt`:
- Record `case_id`, required `output_contract` fields, required panels, filenames, canvas constraints, and SHA-256 hashes.
- Render ONLY the 1–2 specific PDF pages containing target figures/legends (instead of rendering the whole PDF):
```bash
python3 "$SKILL_DIR/scripts/source_intake.py" render-page \
  /input/paper.pdf /app/work/page_fig3.png --page 5 --dpi 180
python3 "$SKILL_DIR/scripts/source_intake.py" crop \
  /input/paper.pdf /app/work/crop_fig3.png --page 5 --rect 50 80 545 460 --dpi 260
```

---

### Step 2 — Choose the Best Authoring Route Per Panel

#### Route A1 — Rich Native Pure-Vector Biological SVG (Recommended for Publication Mechanisms & Multi-Organelle Pathways)
For complex biological mechanisms (`figure03`-style schematics with curved lipid bilayers, transmembrane receptor domains, mitochondria/ER/vesicles, nuclear pores, DNA promoters, enzymatic cycles, or rich journal conventions), **write a clean Python script that directly generates layered, pure-vector native SVG** and a companion JSON evidence ledger:
- Follow `$SKILL_DIR/references/bio_visual_grammar.md` and copy/adapt crisp pure-vector motifs from `$SKILL_DIR/references/native_svg_patterns.md`.
- Organize into named Inkscape layers (`layer-compartments`, `layer-interactions`, `layer-entities`, `layer-labels`, `layer-legend`) with stable IDs (`compartment-...`, `node-...`, `edge-...`) and `data-evidence="..."`.

#### Route A2 — Structured Pathway Graph Helper (`scripts/diagram.py`)
For clean compartmentalized signaling/regulatory networks where structured boxes + typed edges fit directly, write `/app/work/pathway_spec.json` (see `$SKILL_DIR/references/graph_schema.md` & `$SKILL_DIR/examples/pathway_spec.json`):
```json
{
  "input_id": "case", "title": "Pathway", "canvas": [1100, 720],
  "sources": [{"id": "S1", "file": "paper.pdf", "locator": "p.5 Fig.3A"}],
  "compartments": [{"id": "mem", "label": "Plasma Membrane", "style": "membrane", "box": [30,200,1040,38], "evidence": ["S1"]}],
  "nodes": [{"id": "rec", "label": "IL-6R", "kind": "receptor", "at": [280,219], "ptms": ["P"], "evidence": ["S1"]}],
  "edges": [{"id": "e1", "from": "rec", "to": "stat3", "relation": "activation", "evidence": ["S1"]}]
}
```
```bash
python3 "$SKILL_DIR/scripts/diagram.py" \
  /app/work/pathway_spec.json /app/output/figure.svg \
  --report /app/output/evidence_ledger.json
```

#### Route B — Source-Preserving Surgical SVG Edit (`scripts/artifact.py`)
Inventory the original SVG first, then apply verified surgical edits (`edit-text`, `edit-attr`, or `edit-batch` — each checks canonical XML `c14n` identity after reverting edits, proving `other_xml_changes: false`). See `$SKILL_DIR/references/source_edits_and_charts.md`:
```bash
python3 "$SKILL_DIR/scripts/artifact.py" inspect /input/original.svg \
  --report /app/work/svg_inventory.json

python3 "$SKILL_DIR/scripts/artifact.py" edit-text \
  /input/original.svg /app/output/edited.svg \
  --id target-id --before "Old Label" --after "New Label" \
  --report /app/output/edit_report.json
```
*(Use `--substring` for an exact literal replacement inside a longer text run, or `edit-batch` for multiple text/attribute edits.)*

#### Route C — Source-Data Quantitative Panels (`scripts/chart.py` OR Dedicated Matplotlib)
Never digitize numbers from screenshots when source CSV/TSV/XLSX tables are provided!
- For clean bar/line/scatter plots with exact interval error bars and row-level `svg_id` provenance (`row-<line>`):
```bash
python3 "$SKILL_DIR/scripts/chart.py" \
  /input/assay_data.csv /app/output/panel_b.svg \
  --report /app/output/chart_report.json \
  --kind bar --x condition --x-type category --y value --series group \
  --lower ci_low --upper ci_high \
  --title "Assay Response (n=4)" --xlabel "Condition" --ylabel "Response (unit)"
```
- **For specialized plots outside `chart.py`** (broken/dual axes, facets, heatmaps, violin/box plots, Kaplan-Meier, significance brackets), write a dedicated Matplotlib script with `svg.fonttype = 'none'` and `pdf.fonttype = 42` so all labels stay natively editable, and record the plotted rows/source table locators in a JSON report.

#### Route D — Multi-Panel Editable Composition (`scripts/artifact.py compose`)
When combining separate panel SVGs (e.g., Panel A pathway + Panel B chart) into one layered editable figure with bold panel letters and collision-safe ID prefixing:
```bash
python3 "$SKILL_DIR/scripts/artifact.py" compose \
  --panel A=/app/work/panel_a.svg --panel B=/app/work/panel_b.svg \
  --cols 2 --out /app/output/figure.svg --report /app/output/compose_report.json
```

---

### Step 3 — Render Verified Vector PDF/PNG & Visual Audit

Render EVERY final SVG via `artifact.py render` (`inkscape` -> `rsvg-convert` -> `cairosvg` -> `pymupdf`):
```bash
python3 "$SKILL_DIR/scripts/artifact.py" render \
  /app/output/figure.svg /app/output/figure \
  --dpi 300 --expect-text "KeyEntity" --report /app/output/render_report.json
```
**Visually inspect `/app/output/figure.png`** against the primary source one entity and interaction at a time: check activation vs. T-bar endpoints, compartment boundaries, readable non-overlapping text, gene italics, legend consistency, and units. Fix any issue in the source SVG and re-render.

---

### Step 4 — Assemble & Verify `/app/output/result.json`

```bash
python3 "$SKILL_DIR/scripts/build_result.py" \
  --case-json /input/case.json \
  --status completed \
  --summary "Concise factual summary of biological mechanism figure, source-grounded entities/interactions, editable SVG, and verified PDF/PNG exports." \
  --svg /app/output/figure.svg \
  --diagram-report /app/output/evidence_ledger.json \
  --render-report /app/output/render_report.json \
  --chart-report /app/output/chart_report.json \
  --edit-report /app/output/edit_report.json \
  --intake-json /app/work/intake_report.json \
  --out /app/output/result.json
```

*(Omit optional report flags not used in this case.)* If `/input/case.json` defines custom `output_contract` keys, write them to `/app/work/extra_fields.json` and pass `--extra-fields /app/work/extra_fields.json`. Report unavailable source files, uncertain directions, or renderer limits honestly in `--uncertainty` (and `--status partial` when a required input is absent).
