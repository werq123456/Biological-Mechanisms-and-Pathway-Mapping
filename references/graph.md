# Graph input and SVG workflow

Execute `python scripts/diagram.py INPUT.json figure.svg --report evidence.json`. It creates the figure and element-to-source map. Nothing in the input is inferred from the canvas. Start from [the synthetic example](../examples/mechanism.json). Use stable ASCII IDs starting with a letter or underscore; labels can use Unicode and explicit newlines.

| Field | Format and meaning |
|---|---|
| `input_id`, `title`, `subtitle` | Source/work order identity and page heading. Subtitle is optional. |
| `canvas` | `[width, height]` in SVG/CSS pixels; origin at top left. |
| `sources` | `[{id, file, locator, version?, notes?}]`. Locate a paper by PDF page, figure/panel and the relevant sentence or caption. Locate tabular input by sheet/range or row/column. Record actual versions or SHA-256. Add further metadata when known. |
| `compartments` | `[{id, label, box:[x,y,w,h], fill?, radius?, evidence:[source_id,…]}]`. Rendered in input order. For a membrane, use a narrow rectangular lane and center the receptor explicitly on it. |
| `nodes` | `[{id,label,kind,at:[cx,cy],size:[w,h]?,compartment?,italic?,evidence:[…],uncertainty?}]`. Default size is 140×48. Use `entity_id`, `species`, `state` and `aliases` as optional provenance fields when documented. |
| `edges` | `[{id,from,to,relation,evidence:[…],label?,via:[[x,y],…]?,label_at:[x,y]?,uncertainty?,value?}]`. Use `effect` and `feedback` as provenance fields where relevant. The drawn order follows source → waypoints → target. To show directed binding with evidence, set `directed:true`. |
| `legend_at`, `legend_title`, `relation_labels`, `uncertainty_label` | Optional title position and label overrides. Style meanings stay the same. `legend:false` is available when a separately composed key is required. |
| `edge_width` | Optional `{label,domain:[min,max],range:[thin,thick]}`. Use units in the label. Values map linearly, and the key draws both endpoints. Supply the evidence for the values and record the reason for the selected domain. |

Node kinds are `gene`, `rna`, `protein`, `complex`, `receptor`, `ligand`, `metabolite`, `process`, `phenotype`, `cell` and `unknown`. Italics are explicit so the author retains the naming convention for the organism. A node with missing support requires an uncertainty string. An uncertain node uses a dashed border. An uncertain edge carries a visible `?` and retains its relation glyph. Record the reason in the uncertainty field. If direction is unresolved, use `unknown` or `association` without an arrow until it is confirmed.

| Relation | Appearance |
|---|---|
| `activation` | Solid arrowhead |
| `inhibition` | Terminal bar |
| `binding` | Neutral link, or arrow for explicitly directed binding |
| `association` | Dashed neutral link |
| `phosphorylation`, `dephosphorylation`, `ubiquitination`, `modification` | Diamond with relation-specific stroke. Label the precise change on the route, including site only when supplied. |
| `transport` | Dashed open arrow |
| `recruitment` | Solid open arrow |
| `conversion` | Dash-dot arrow |
| `unknown` | Dotted neutral link |

Groups `node-ID`, `edge-ID`, `compartment-ID` and optional `label-ID` preserve display roles and evidence references. The JSON report retains the source and element objects. Its `drawn_geometry` adds actual route points, end marks, stroke widths, displayed label lines and their layout checks. Labels wrap at spaces and remain editable. Increase the box or add meaningful line breaks if the full label cannot fit.

For an obstructed same-compartment connection with omitted `via`, the renderer tries a clear route within that compartment. It respects explicit `via` and `label_at`, and leaves cross-compartment, transport and feedback routes to the author. If needed, add waypoints to preserve a boundary crossing or separate overlaid relations. Compare the rendered diagram with the source at the requested display size and trace each head or bar to its actual target.
