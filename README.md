# Biological Mechanism and Pathway Mapping

An Agent Skill for source-grounded mechanism drawing, source-preserving figure edits and charts from supplied data. The diagram helper maps explicit entity and interaction records to named SVG objects and derives its key from the styles actually used. Source locations travel with the editable figure. The export helper checks the PDF and creates a PNG from the same page.

## Use

Open [SKILL.md](SKILL.md) and supply the work order and its original materials. In Harbor the Agent reads the contract in `/input/case.json` and writes the final outputs under `/app/output`. The Skill is installed under `/skills/weekly-skill`. In a standalone checkout the code lives in `scripts/`. Files are local and the scripts require no network access or personal credentials.

| Tool | Runtime |
|---|---|
| `scripts/diagram.py` | Python 3.9+ standard library. |
| `scripts/artifact.py` | `lxml` 4.9+ and `PyMuPDF` 1.23+. Optional Inkscape executable or CairoSVG package. |
| `scripts/chart.py` | Matplotlib 3.6+. |

Use installed packages first. In a standalone environment, `python -m pip install -r requirements.txt` installs the Python dependencies. SVG uses DejaVu Sans and a Noto Sans fallback. Check coverage when the supplied labels need other alphabets or special characters.

## Minimal example

[The supplied brief](examples/input.md), [mechanism ledger](examples/mechanism.json), and [example editable figure](examples/example.svg) use synthetic placeholders for illustration. Run from the checkout root:

```bash
python scripts/diagram.py examples/mechanism.json work/demo.svg --report work/evidence.json
python scripts/artifact.py render work/demo.svg work/demo --dpi 180 \
  --expect-text "Illustrative signaling map" --report work/export.json
python scripts/artifact.py edit-text work/demo.svg work/demo-revised.svg \
  --id node-signal --before "Signal A" --after "Cue A" --report work/change.json
```

This produces an editable SVG, PDF, PNG, evidence JSON and export report. The last command produces a second SVG plus a change report tied to the original checksum. In formal runs, assemble the result fields requested by the case, using the same evidence and export checks. [Graph fields](references/graph.md) · [Chart and edit recipes](references/source-workorders.md)

## Scope and maintenance

The helpers implement explicit drawing and verification; the Agent performs scientific interpretation of the input and visual review. Multi-panel composites, uncommon encodings and native formats can need a case-specific editor or script. See the graph input reference and renderer diagnostics for validating alternative paths. When updating a relation glyph, change its definition in `scripts/diagram.py` so the key uses the same drawing. Regenerate the sample SVG after changes to the sample ledger or renderer. Version 1.0.0.
