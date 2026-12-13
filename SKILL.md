---
name: biological-mechanism-pathway-mapping
description: Draw, reconstruct, compose, or surgically edit source-grounded biological mechanism and signaling pathway figures plus their linked quantitative data panels. Produces 100% pure-vector, layered, natively editable SVG figures (with subcellular compartments, lipid bilayer & nuclear envelope motifs, gene/protein nomenclature italics, PTM badges, multi-subunit complexes, blunt T-bar inhibition vs activation arrows, and self-consistent data colorbars/legends), verified vector PDF and RGB PNG exports, and element-level source provenance ledgers.
---

# Biological Mechanism & Pathway Mapping Skill

Deliver **mechanistically accurate, 100% pure-vector editable** biological pathway diagrams, source-preserving SVG edits, and source-data quantitative panels—backed by element-level evidence ledgers and verified PDF/PNG exports.

> **Paths in Harbor:** Read `/input/case.json`, `task.md`, and real input files under `/input`. Write scratch work under `/app/work` and final deliverables under `/app/output` (including `/app/output/result.json`). Resolve bundled scripts relative to `/skills/weekly-skill/scripts/`.

---

## Step 1: Evidence & Asset Intake (Every Case)

Run ONE command to hash every real input file, extract page-indexed PDF text with figure/table caption detection, summarize CSV/TSV/XLSX sheets, inventory supplied SVGs, and check installed renderers:

```bash
python /skills/weekly-skill/scripts/source_intake.py inspect \
  --input-dir /input --work-dir /app/work/intake --render-pages
```

Read `/app/work/intake/intake_report.json` and the extracted paper text (`/app/work/intake/pdf_text/*.txt`). If a dense PDF figure or legend needs close visual inspection, crop it at high DPI:

```bash
python /skills/weekly-skill/scripts/source_intake.py crop \
  /input/paper.pdf /app/work/crops/fig3.png \
  --page 5 --rect 60 90 540 460 --dpi 260
```

- **Read actual primary sources:** Never invent pathway steps, gene/protein names, modification sites, expression values, or units from filenames or domain labels.
- **Plan early, save early:** Map every required panel (new pathway drawing, reconstruction, surgical SVG edit, or source-table chart) and save a verified deliverable + provisional `/app/output/result.json` before spending turns on cosmetic polish.

---

## Step 2: Choose the Panel Workflow(s)

### Path A — Draw or Reconstruct a Biological Mechanism / Pathway (`scripts/diagram.py`)
Consult [references/bio_visual_grammar.md](references/bio_visual_grammar.md) and [references/graph_schema.md](references/graph_schema.md).
1. **Build an evidence-first JSON ledger** (`/app/work/pathway_spec.json`):
   - **Subcellular topology:** Put `compartments` in back-to-front order (`extracellular`, `cytosol`, `membrane` with `"style": "membrane"` lipid bilayer, nested `nucleus` with `"style": "nucleus"` dashed double envelope). Place transmembrane `receptor` nodes squarely across the membrane band.
   - **Entity fidelity:** Use distinct IDs for distinct states (e.g., cytosolic monomer vs. phosphorylated nuclear dimer). Use `"italic": true` for gene symbols (human *STAT3*, mouse *Stat3*), upright for proteins (`STAT3`), `"members": [...]` for multi-subunit `complex` boxes, and `"ptms": [{"label":"P","site":"Tyr705"}]` for verified PTM sites. Leave `"auto_size": true` (default) so full biological labels NEVER truncate or clip.
   - **Typed interaction semantics:** Never use generic arrows for everything—use `activation` (solid arrow), `inhibition` (**blunt T-bar**), `binding` (undirected line unless `"directed": true` is proven), `association` (dashed neutral), `phosphorylation` / `ubiquitination` / `modification` (diamond), `transport` (dashed open arrow across a compartment boundary), `recruitment` (open arrow), `conversion` (dash-dot arrow), or `unknown` (dotted + `?` with explicit `"uncertainty"`). Route feedback loops cleanly around the perimeter with `"via": [[x,y], ...]`.
   - **Quantitative encoding:** Only use `node_color` (`color_value`), `node_size_scale` (`size_value`), or `edge_width` (`value`) when exact source numbers exist; `diagram.py` draws self-consistent vector colorbars and scale keys automatically.
   - **Pure vector rule:** `diagram.py` uses ZERO SVG `<filter>` / `<feDropShadow>` effects so vector output renders crisply across Inkscape, `rsvg-convert`, CairoSVG, and PyMuPDF.
2. **Generate editable SVG + evidence ledger:**
   ```bash
   python /skills/weekly-skill/scripts/diagram.py \
     /app/work/pathway_spec.json /app/output/figure.svg \
     --report /app/output/evidence_ledger.json
   ```
   Review `layout_warnings` (advisory) and adjust coordinates or `via` / `label_at` if any crossing or overlap hurts readability.

### Path B — Source-Preserving Surgical Edit of an Existing SVG (`scripts/artifact.py`)
Never redraw an existing editable `.svg` from scratch when targeted edits are requested! See [references/source_edits_and_charts.md](references/source_edits_and_charts.md):
```bash
python /skills/weekly-skill/scripts/artifact.py inspect /input/original.svg \
  --report /app/work/svg_inventory.json

# Single text edit (--substring for partial run), edit-attr, or edit-batch:
python /skills/weekly-skill/scripts/artifact.py edit-text \
  /input/original.svg /app/output/edited.svg \
  --id target-id --before "Old Label" --after "New Label" \
  --report /app/output/edit_report.json
```
Every edit verifies canonical XML (`c14n`) identity after reverting the requested change (`other_xml_changes: false`).

### Path C — Plot Quantitative Data Panels Directly from Source Tables (`scripts/chart.py`)
Never read points off a bitmap screenshot when CSV/TSV/XLSX data is supplied:
```bash
python /skills/weekly-skill/scripts/chart.py \
  /input/assay_data.csv /app/output/panel_b.svg \
  --report /app/output/chart_report.json \
  --kind bar --x condition --x-type category --y value --series group \
  --lower ci_low --upper ci_high \
  --title "Measured Response (n=4)" --xlabel "Condition" --ylabel "Response (unit)"
```
*(Keeps all text editable with `svg.fonttype='none'`, tags every bar/marker with `row-<line>`, supports `--log-y`, `--hline`, `--panel-label`, `--tsv`, and `--skip-missing`.)*

### Path D — Combine Multi-Panel Figures (`scripts/artifact.py compose`)
When a work order requests multi-panel figures (e.g., Panel A pathway + Panel B data chart), merge them into one layered, fully editable SVG with bold panel letters and collision-safe ID prefixing:
```bash
python /skills/weekly-skill/scripts/artifact.py compose \
  --panel A=/app/work/panel_a.svg --panel B=/app/work/panel_b.svg \
  --cols 2 --out /app/output/figure.svg --report /app/output/compose_report.json
```

---

## Step 3: Render Verified PDF/PNG, Visually Inspect, & Package `result.json`

1. **Render every final SVG to a verified 1-page vector PDF and RGB PNG:**
   ```bash
   python /skills/weekly-skill/scripts/artifact.py render \
     /app/output/figure.svg /app/output/figure \
     --dpi 300 --expect-text "STAT3" --report /app/output/render_report.json
   ```
   **Visually inspect the rendered PNG** for clipped text, crossing arrows, wrong T-bar vs. arrow endpoints, compartment boundaries, legend clarity, and fidelity to the primary paper. Fix any issue in the source JSON/SVG and re-render.
2. **Assemble `/app/output/result.json` honoring all `/input/case.json` `output_contract` fields:**
   ```bash
   python /skills/weekly-skill/scripts/build_result.py \
     --case-json /input/case.json \
     --svg /app/output/figure.svg \
     --diagram-report /app/output/evidence_ledger.json \
     --render-report /app/output/render_report.json \
     --chart-report /app/output/chart_report.json \
     --edit-report /app/output/edit_report.json \
     --intake-json /app/work/intake/intake_report.json \
     --out /app/output/result.json
   ```

---

## Hard Scientific & Honesty Guardrails
- **Never fabricate mechanisms, sites, error bars, or citations:** Mark unconfirmed branches, missing directions, or absent source files honestly in `uncertainty` and `result.json` (use `status: "partial"` if a required input is unavailable).
- **Keep everything natively editable:** Always deliver layered vector `.svg` alongside `.pdf` and `.png`; never flatten editable vector layers into raster screenshots to hide layout flaws.
