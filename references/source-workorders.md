# Source data and source-preserving edits

## Bind a markup request to the source file

Record the original file, its hash, panel and stable object ID, requested change, and elements to preserve. For SVG, run `artifact.py inspect` first. The default edit finds one exact `text` or `tspan` segment inside that ID. Use `--substring` for one literal occurrence inside a run, such as `10` in a label beginning with `Dose 10`. A cross-span or ambiguous edit needs a narrower native change and a structural comparison. Preserve comments, namespaces, SVG geometry, linked assets, styles and text.

```bash
python scripts/artifact.py inspect figure.svg --report inventory.json
python scripts/artifact.py edit-text figure.svg updated.svg --id target-group \
  --before "old label" --after "new label" --report change.json
python scripts/artifact.py render updated.svg final/updated --dpi 300 \
  --expect-text "new label" --report final/export.json
```

For Office or another native diagram format, edit the existing native object in an installed compatible tool and save a copy. Export PDF and/or PNG from that editor, then inspect the resulting pages. For diagrams containing linked inputs, keep file paths relative and deliver the referenced files when redistribution is allowed. Do not flatten editable layers merely to resolve a renderer mismatch.

## Plot source tables

`chart.py` creates editable bar, line or scatter charts from tidy CSV/TSV. Each plotted row has an `svg_id` for its bar or marker. Use `--x-type number` for numeric line or scatter axes and `--x-type category` for categorical axes. The helper keeps first-seen category and group order, sorts line segments by x, and groups bars without aggregation. It refuses missing values unless omission is requested and recorded. Error bars use supplied lower/upper endpoints. Use a panel-specific plotting script for log axes, facets, significance annotations or other requirements outside this helper.

```bash
python scripts/chart.py measured.csv chart.svg --report chart-data.json \
  --kind bar --x condition --x-type category --y estimate --series group \
  --lower ci_low --upper ci_high --title "Assay response" \
  --xlabel "Condition" --ylabel "Response (source unit)"
python scripts/artifact.py render chart.svg chart --dpi 300 --report chart-export.json
```

If the work order supplies an Excel sheet, embedded vector chart or paper table, extract an auditable tidy table with original sheet/row/column or page/table locators before charting. Document steps such as unit conversion or normalization. Distinguish separate observations from derived uncertainty or group means; a request to show error bars does not authorize invented intervals. Match the number of marks and plotted values to the selected source rows. Keep the chart source, input mapping, axis/scale checks and export checks together. Verify legends and category order in the final raster, including the actual tick text and units.

## Render diagnostics

`artifact.py render` prefers Inkscape, then CairoSVG, then PyMuPDF. The same checked PDF is rasterized for PNG. Check for a one-page nonblank PDF, native SVG text/group objects, missing fragment IDs, external assets, glyph substitution, rasterized panels, overflow and effective DPI. The `--expect-text` flag can be repeated for key extractable phrases. When the original uses features that render differently, compare the preview to the native editor and use that editor's exporter. File opening confirms format validity; a visual comparison is still required to check source fidelity.
