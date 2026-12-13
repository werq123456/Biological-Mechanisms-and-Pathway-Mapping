# Synthetic Offline Biological Mechanism Brief (Illustrative Fixture Only)

> **Notice:** Synthetic offline example created solely to verify `scripts/diagram.py`, `scripts/chart.py`, and `scripts/artifact.py`. Not derived from any formal competition case.

1. **Extracellular trigger (S1):** Extracellular cytokine `IL-6` binds and activates the transmembrane `IL-6R / gp130` receptor complex spanning the plasma membrane.
2. **Cytosolic phosphorylation cascade (S2):** Activated `IL-6R / gp130` activates receptor-associated kinase `JAK1/2`, which phosphorylates cytosolic `STAT3` at `Tyr705`.
3. **Dimerization & nuclear translocation (S3):** Phosphorylated `STAT3` forms a `STAT3 Homodimer` complex (`p-STAT3`, `p-STAT3`) that translocates across the nuclear envelope into the nucleus to activate transcription of target gene *SOCS3* (human gene symbol italicized).
4. **Negative feedback inhibition (S4):** Induced `SOCS3` protein (`log2FC = +2.1` in stimulated cells; undergoes `Ub` turnover) directly inhibits `JAK1/2` kinase activity (blunt T-bar negative feedback loop), attenuating sustained `STAT3` phosphorylation.
5. **Putative crosstalk (S5):** A hypothesized secondary link between `STAT3 Homodimer` and `MAPK/ERK` branch remains unconfirmed in this assay (mark as uncertain).
