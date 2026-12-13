# Pathway Specification Schema (`scripts/diagram.py`)

Run:
```bash
python /skills/weekly-skill/scripts/diagram.py /app/work/pathway_spec.json \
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
