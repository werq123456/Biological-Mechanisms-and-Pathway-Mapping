# Synthetic Example Output Summary (Illustrative Offline Fixture Only)

> **Notice:** Produced by running `python scripts/self_test.py` on the synthetic IL-6 / JAK-STAT3 / SOCS3 example (`examples/pathway_spec.json` + `examples/assay_data.csv`). Not a formal competition output.

1. **Pure-Vector Biological Pathway (`diagram.py` + `artifact.py render`)**:
   - Generates a layered, 100% pure-vector editable SVG (`0` `<filter>` elements) with plasma membrane lipid bilayer, dashed double nuclear envelope, PTM state badges (`P:Tyr705`, `Ub`), multi-subunit complex pills (`p-STAT3`, `p-STAT3`), italicized human gene symbol (*SOCS3*), blunt T-bar negative feedback inhibition, uncertain putative crosstalk (`?` + dashed box), diverging `Expression log2FC` colorbar, and `Evidence confidence` stroke-width key.
   - Exports a verified 1-page vector PDF and 300-DPI RGB PNG with extractable text checks passing.
2. **Source-Table Quantitative Bar Chart (`chart.py`)**:
   - Plots `examples/assay_data.csv` with asymmetric 95% CI error bars, Okabe-Ito colorblind-safe grouping (`WT` vs `STAT3-KO`), editable SVG text (`svg.fonttype = 'none'`), and row-level `svg_id` provenance (`row-2`..`row-7`).
3. **Source-Preserving Surgical SVG Edit (`artifact.py edit-text` / `edit-batch`)**:
   - Updates a label and attribute inside the generated SVG and verifies `other_xml_changes: false` via canonical XML (`c14n`) round-trip reversion.
4. **Multi-Panel Composition (`artifact.py compose` + `render`)**:
   - Combines Panel A (Pathway) and Panel B (qPCR Bar Chart) into a single editable multi-panel vector SVG with bold panel letters (`A`, `B`) and collision-safe ID prefixing, then renders to verified PDF & PNG.
