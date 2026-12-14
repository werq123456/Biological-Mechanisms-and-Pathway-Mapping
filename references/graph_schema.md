# Pathway Specification Schema (`scripts/diagram.py`)

Run:
```bash
python3 "$SKILL_DIR/scripts/diagram.py" /app/work/pathway_spec.json \
  /app/output/figure.svg --report /app/output/evidence_ledger.json
```

Use stable ASCII IDs matching `[A-Za-z_][A-Za-z0-9_.-]*`. Labels support full Unicode and explicit `\n` line breaks. See `examples/pathway_spec.json` for a complete working example.

## Top-Level Fields

| Field | Type / Format | Notes |
|---|---|---|
| `input_id` | string | Case or work-order identifier. |
| `title`, `subtitle` | string | Figure headline and optional subtitle. |
| `canvas` | `[width, height]` | CSS px, origin top-left (height auto-expands cleanly if legend needs extra room). |
| `auto_size` | bool (default `true`) | Auto-expands node boxes cleanly if text/members exceed default size (never truncates with `...`). |
| `sources` | `[{id, file, locator, version?, notes?}]` | Exact PDF page + figure/panel/sentence or CSV/XLSX sheet/row/column. |
| `compartments` | `[{id, label, box:[x,y,w,h], style?, fill?, stroke?, radius?, evidence:[...]}]` | Rendered in input order (put outer `cytosol` before nested `nucleus`). `style`: `"default"` \| `"membrane"` \| `"nucleus"`. |
| `nodes` | `[{id, label, kind, at:[cx,cy], size?, compartment?, italic?, sublabel?, members?, ptms?, color_value?, size_value?, entity_id?, species?, state?, aliases?, evidence:[...], uncertainty?}]` | `kind`: `gene`, `rna`, `protein`, `complex`, `receptor`, `ligand`, `metabolite`, `process`, `phenotype`, `cell`, `unknown`. `ptms`: e.g. `["P"]` or `[{"label":"P","site":"Tyr705"}]`. `members`: list of subunit strings rendered as pills inside `complex`. |
| `edges` | `[{id, from, to, relation, evidence:[...], label?, via?, label_at?, directed?, value?, effect?, feedback?, uncertainty?}]` | `relation`: `activation`, `inhibition`, `binding`, `association`, `phosphorylation`, `dephosphorylation`, `ubiquitination`, `modification`, `transport`, `recruitment`, `conversion`, `unknown`. |
| `node_color` | `{label, domain:[min,max], palette?}` | Optional quantitative fill scale (`palette`: `"diverging"` \| `"sequential"` \| `"viridis_lite"` \| 2–3 hex list). Draws pure-vector colorbar in legend. |
| `node_size_scale` | `{label, domain:[min,max], range:[min_s,max_s]}` | Optional proportional box scale (`0.5..2.2`). |
| `edge_width` | `{label, domain:[min,max], range:[thin,thick]}` | Optional stroke-width scale with units in `label`; drawn in legend. |
| `legend`, `legend_at`, `legend_title` | bool, `[x,y]`, string | Legend defaults to `true` near bottom left. |

## Output Guarantees
- Generates Inkscape-compatible named SVG layers (`layer-compartments`, `layer-interactions`, `layer-entities`, `layer-badges`, `layer-labels`) and stable IDs (`compartment-<id>`, `node-<id>`, `edge-<id>`, `label-<id>`, `ptm-<id>-<n>`) carrying `data-evidence`, `data-kind`, and `data-relation`.
- Outputs an inspectable JSON evidence ledger containing all sources, elements, encodings, `drawn_geometry`, and advisory `layout_warnings` (never blocks valid scientific entities).

## Optional table binding and export

Add a source entry with id, file, locator and version. Resolve files relative to the spec or give absolute paths. Add this property inside the relevant object, replacing the example keys.

```json
{"bind":{"color_value":{"source":"DATA","key":"id","match":"jak12","column":"log2FC"}}}
```

Use original UTF-8 CSV or TSV headers and a unique row key. Omit a numeric field to load it from the table on each run. An explicit value is an assertion. Structural fields must be declared and are checked for agreement. Use color_value or size_value for nodes and value for edges. When a signed color domain crosses zero the default center is zero. Use center inside the domain for another supported reference. Use from, to and relation for edge checks.

The report records file digests, cells, line numbers and raw values under sources and source_checks. Optional source sha256 pins a revision. A missing bound file, ambiguous key or disagreement stops generation. Check warnings for unavailable unbound sources manually. For prose, use locators and inspect the actual pages. Do not create a table from the drawing itself to claim independent evidence.

Append --export --dpi 300 to render beside the SVG. Check export.verdict, PNG pixel dimensions, PDF page size and source hash. Re-render after any edit.
