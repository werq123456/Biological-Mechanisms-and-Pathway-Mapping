# Source Intake, Source-Preserving SVG Edits, Charts & Multi-Panel Composition

## 1. Evidence & Asset Intake (`scripts/source_intake.py`)
```bash
python3 "$SKILL_DIR/scripts/source_intake.py" inspect \
  --input-dir /input --work-dir /app/work
```
- Hashes every file under `/input` (SHA-256), writes `/app/work/intake_summary.md` + `/app/work/intake_report.json`, extracts page-indexed PDF text with figure/table caption detection, summarizes CSV/TSV/XLSX sheets/columns, inventories existing `.svg` files, and lists installed SVG renderers (`inkscape`, `rsvg-convert`, `cairosvg`, `pymupdf`).
- To visually inspect a specific PDF figure page or zoom in on a dense legend before drawing/reconstructing:
```bash
python3 "$SKILL_DIR/scripts/source_intake.py" render-page \
  /input/paper.pdf /app/work/page_fig3.png --page 5 --dpi 180
python3 "$SKILL_DIR/scripts/source_intake.py" crop \
  /input/paper.pdf /app/work/crops/fig3.png \
  --page 5 --rect 60 90 540 460 --dpi 260
```

## 2. Source-Preserving Surgical SVG Edits (`scripts/artifact.py`)
When a work order asks to edit an existing `.svg`, **never redraw from scratch**—inventory it first, then apply verified surgical edits that preserve all unaffected groups, paths, transforms, namespaces, and styles:

```bash
# Step 1: Inventory exact element IDs and text runs
python3 "$SKILL_DIR/scripts/artifact.py" inspect /input/original.svg \
  --report /app/work/svg_inventory.json

# Step 2A: Single label edit (use --substring to replace inside a longer text run)
python3 "$SKILL_DIR/scripts/artifact.py" edit-text \
  /input/original.svg /app/output/edited.svg \
  --id node-stat3 --before "STAT3" --after "STAT3 (p-Tyr705)" \
  --report /app/output/edit_report.json

# Step 2B: Single attribute edit (e.g., fill color or stroke width)
python3 "$SKILL_DIR/scripts/artifact.py" edit-attr \
  /input/original.svg /app/output/edited.svg \
  --id edge-feedback --attr stroke --after "#b02a37" \
  --report /app/output/edit_report.json

# Step 2C: Batch text + attribute edits in one atomic verified pass
python3 "$SKILL_DIR/scripts/artifact.py" edit-batch \
  /input/original.svg /app/work/edits.json /app/output/edited.svg \
  --report /app/output/edit_report.json
```
Every edit command automatically reverts the applied edits on the serialized output and checks canonical XML (`c14n`) identity against the original, proving `other_xml_changes: false`.

## 3. Source-Table Editable Vector Charts (`scripts/chart.py`)
Never digitize points from a bitmap screenshot when the CSV/TSV/XLSX source table is supplied! Plot directly from the audited table:

```bash
python3 "$SKILL_DIR/scripts/chart.py" \
  /input/assay_data.csv /app/output/panel_b.svg \
  --report /app/output/chart_report.json \
  --kind bar --x condition --x-type category --y fold_change --series genotype \
  --lower ci_low --upper ci_high \
  --title "STAT3 Target Induction (qPCR, n=4)" \
  --xlabel "Stimulation" --ylabel "Relative mRNA (fold vs. Ctrl)"
```
- Keeps all labels editable (`svg.fonttype = 'none'`), tags every bar/marker with `id="row-<csv_line>"`, and uses Okabe-Ito colorblind-safe colors. Supports `--log-y`, `--hline`, `--panel-label`, `--tsv`, and `--skip-missing`.
- For specialized charts outside `chart.py` (facets, broken axes, heatmaps, violin/box plots, Kaplan-Meier, or significance brackets), write a dedicated Matplotlib script with `svg.fonttype = 'none'` and `pdf.fonttype = 42` so every label stays editable.

## 4. Multi-Panel Vector Composition (`scripts/artifact.py compose`)
Combine a pathway diagram (`Panel A`) and quantitative chart (`Panel B`) into one layered, fully editable multi-panel vector SVG with collision-safe ID prefixing:

```bash
python3 "$SKILL_DIR/scripts/artifact.py" compose \
  --panel A=/app/work/panel_a.svg \
  --panel B=/app/work/panel_b.svg \
  --cols 2 --title "Cytokine-Driven JAK-STAT3 Feedback Circuit" \
  --out /app/output/combined_figure.svg \
  --report /app/output/compose_report.json
```

## 5. Verified Vector PDF & High-DPI PNG Export (`scripts/artifact.py render`)
```bash
python3 "$SKILL_DIR/scripts/artifact.py" render \
  /app/output/figure.svg /app/output/figure \
  --dpi 300 --expect-text "STAT3" --report /app/output/render_report.json
```
Prefers `inkscape` -> `rsvg-convert` -> `cairosvg` -> `pymupdf`, verifies 1-page non-blank PDF, extracts text phrases, and rasterizes an RGB PNG from that exact PDF for visual inspection.
