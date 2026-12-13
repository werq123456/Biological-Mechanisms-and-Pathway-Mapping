# Biological Visual Grammar & Nomenclature Standards

Follow these strict domain conventions whenever authoring or reconstructing a biological mechanism or signaling pathway figure. Every visual primitive carries mechanistic meaning—never use arrows, colors, or boxes decoratively.

## 1. Entity Nomenclature & Disambiguation
- **Gene vs. Protein typography (species-aware):**
  - Human genes: ALL-CAPS *italics* (`italic: true`, e.g., *STAT3*, *TP53*, *SOCS3*). Human proteins: ALL-CAPS upright (`STAT3`, `p53`, `SOCS3`).
  - Mouse/rat genes: Title-case *italics* (`italic: true`, e.g., *Stat3*, *Trp53*). Mouse/rat proteins: ALL-CAPS upright (`STAT3`, `TRP53`).
  - Preserve the exact species prefix, isoform, or mutant notation given in the primary paper (e.g., `KRAS G12D`, `p-STAT3 (Tyr705)`). Never silently rename aliases without documenting `aliases` and `entity_id` in the JSON ledger.
- **Entity kinds (`kind`):** Distinguish `gene`, `rna`, `protein`, `complex` (double-border container with explicit `members` pills), `receptor` (placed straddling the membrane boundary), `ligand`, `metabolite`, `process`, `phenotype`, `cell`, and `unknown`.
- **Distinct biological states need distinct IDs:** If a protein translocates (cytosolic vs. nuclear) or undergoes PTM/oligomerization (monomer vs. phosphorylated dimer), create separate state nodes (e.g., `stat3_cyto`, `stat3_dimer_nuc`) connected by `phosphorylation` / `transport` / `conversion` edges rather than collapsing time and space into one node.

## 2. Typed Interaction Semantics (Redundant Visual Cues)
Never use generic arrows for inhibition or undirected binding! Every relation pairs distinct color + arrowhead/terminator + dash style:
- **`activation`**: Solid line + filled pointed arrowhead (`#15694e`).
- **`inhibition`**: Solid line + **perpendicular blunt T-bar** (`#b02a37`).
- **`binding`**: Solid neutral line without arrow (set `"directed": true` ONLY when directional recruitment/targeting is explicitly proven).
- **`association`**: Dashed neutral line without arrow (correlation or co-occurrence; never set `directed: true`).
- **`phosphorylation` / `dephosphorylation` / `ubiquitination` / `modification`**: Hollow diamond terminator + relation-specific stroke/dash; label the exact modification site on the edge (e.g., `p-Tyr705`, `K48-Ub`) ONLY when present in the source.
- **`transport`**: Dashed line + open chevron arrowhead (must cross a real compartment boundary when translocation is claimed).
- **`recruitment`**: Solid line + open chevron arrowhead.
- **`conversion`**: Dash-dot line + filled arrowhead (metabolic or state transition).
- **`unknown`**: Dotted neutral line + `?` label; document the unresolved direction or mechanism in `uncertainty`.

## 3. Subcellular Topology & Directional Flow
- **Canonical vertical/left-to-right flow:** Extracellular space (top) -> Plasma membrane bilayer (`style: "membrane"`, receptor centered squarely across the bilayer) -> Cytosol (middle) -> Organelles / Nucleus (`style: "nucleus"`, dashed double nuclear envelope nested inside cytosol) -> Downstream gene expression / phenotype (bottom or right).
- **Feedback loops:** Route inhibitory or positive feedback loops cleanly around the perimeter using explicit `via` waypoints so they never cut diagonally across intermediate proteins.
- **Parallel / reciprocal edges:** When A and B interact in both directions, `diagram.py` automatically separates parallel edges without explicit `via`, or supply explicit `via` channels for complex multi-node loops.

## 4. Quantitative Encoding & Pure-Vector Render Rules
- **No decorative gradients or `<filter>` drop shadows:** Never add SVG `<filter>` / `<feDropShadow>` elements—they rasterize inconsistently across `rsvg-convert`, CairoSVG, and PyMuPDF. Pure crisp vector geometry renders identically everywhere.
- **Never truncate biological names with `...`:** Leave `auto_size: true` (default) so long protein/complex/site names expand their box cleanly instead of clipping.
- **Data-to-mark fidelity:** Only encode numeric data via `node_color` (with `color_value`), `node_size_scale` (with `size_value`), or `edge_width` (with `value`) when exact source numbers exist. Always include units in the scale `label` so the automatically generated legend matches every mark on the canvas.
