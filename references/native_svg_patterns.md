# Pure-Vector Native Biological SVG Patterns

When a biological mechanism figure needs richer morphology than rectangular boxes—such as curved phospholipid bilayers, transmembrane channels, mitochondria with cristae, vesicles, nuclear pores, DNA helices, enzymatic reaction cycles, or multi-panel publication schematics—author clean **pure-vector native SVG** directly (via a small Python generator script) and validate/render it with `scripts/artifact.py`.

## Universal Rendering Rules (Inkscape / rsvg-convert / CairoSVG / PyMuPDF)
1. **ZERO `<filter>` / `<feDropShadow>`:** Never use SVG Gaussian blur or drop-shadow filters; they rasterize inconsistently or draw black boxes in lightweight SVG engines. Use crisp solid fills, clean borders, and soft background tints instead.
2. **Explicit vector geometry & editable text:** Keep every biological name as native `<text>` with `font-family="DejaVu Sans, Liberation Sans, Arial, sans-serif"`, NEVER convert labels to paths, and NEVER truncate gene/protein/site names with `...`.
3. **Named Inkscape layers & provenance IDs:** Organize root children into `<g id="layer-compartments" inkscape:groupmode="layer" inkscape:label="Compartments">`, `layer-organelles`, `layer-interactions`, `layer-entities`, `layer-labels`, and `layer-legend`. Give every biological entity and edge a stable `id="node-..."` / `id="edge-..."` and `data-evidence="S1 S2"`.
4. **Vector dashes & closed paths:** For dashed arrows or nuclear envelopes, either use `stroke-dasharray` (works in Inkscape/`rsvg-convert`/CairoSVG) or explicit vector subpath segments; for diamonds/arrowheads/polygons, prefer closed `<path d="M... L... Z"/>`.

## Reusable Pure-Vector Motifs

### 1. Curved Plasma Membrane Bilayer (Pure Vector)
```xml
<g id="compartment-membrane" data-evidence="S1">
  <!-- Soft hydrophobic band -->
  <path d="M 40,210 Q 550,185 1060,210 L 1060,242 Q 550,217 40,242 Z"
        fill="#dceaf0" stroke="none"/>
  <!-- Outer and inner phospholipid head-group boundaries -->
  <path d="M 40,210 Q 550,185 1060,210" fill="none" stroke="#4a7c96" stroke-width="2.6"/>
  <path d="M 40,242 Q 550,217 1060,242" fill="none" stroke="#4a7c96" stroke-width="2.6"/>
  <!-- Optional spaced phospholipid head circles generated cleanly in a Python loop -->
</g>
```

### 2. Transmembrane Receptor / Channel Straddling the Bilayer
```xml
<g id="node-receptor" data-kind="receptor" data-evidence="S1">
  <!-- Extracellular ligand-binding domain -->
  <path d="M 272,174 C 272,158 308,158 308,174 L 302,204 L 278,204 Z"
        fill="#d5f2f3" stroke="#0f6e78" stroke-width="1.8"/>
  <!-- Transmembrane helix -->
  <rect x="282" y="202" width="16" height="44" rx="5" fill="#99d6da" stroke="#0f6e78" stroke-width="1.6"/>
  <!-- Intracellular signaling domain -->
  <rect x="266" y="244" width="48" height="30" rx="8" fill="#e0f4f5" stroke="#0f6e78" stroke-width="1.8"/>
  <text x="290" y="264" text-anchor="middle" font-size="12" font-weight="700" fill="#182b3a">IL-6R</text>
</g>
```

### 3. Mitochondrion Silhouette with Inner Cristae
```xml
<g id="compartment-mitochondria" data-evidence="S2">
  <rect x="60" y="340" width="210" height="104" rx="52" fill="#fdf2e9" stroke="#b9770e" stroke-width="2.0"/>
  <path d="M 88,392 C 94,362 114,362 118,384 C 122,406 138,406 142,380
           C 146,356 168,356 172,386 C 176,412 198,412 204,380
           C 210,358 232,360 238,392 C 232,424 198,424 192,404
           C 186,426 144,426 138,402 C 132,424 94,424 88,392 Z"
        fill="#fae5d3" stroke="#c87f20" stroke-width="1.4"/>
</g>
```

### 4. Gene Promoter & Transcriptional Activation Arrow (Nucleus)
```xml
<g id="node-target_gene" data-kind="gene" data-evidence="S3">
  <!-- Chromatin / DNA duplex line -->
  <line x1="720" y1="530" x2="960" y2="530" stroke="#475569" stroke-width="2.4"/>
  <!-- Bent transcription start site (TSS) arrow -->
  <path d="M 790,530 L 790,502 L 824,502" fill="none" stroke="#15694e" stroke-width="2.2"/>
  <path d="M 832,502 L 820,496 L 820,508 Z" fill="#15694e"/>
  <!-- Italicized human gene coding box -->
  <rect x="836" y="514" width="96" height="32" rx="4" fill="#f3e8ff" stroke="#6b3fa0" stroke-width="1.8"/>
  <text x="884" y="535" text-anchor="middle" font-size="14" font-weight="700" font-style="italic" fill="#182b3a">SOCS3</text>
</g>
```

### 5. Activation Arrow vs. Blunt T-Bar Inhibition (Always Explicit & Clear of Box Border)
```xml
<!-- Activation: solid stem + filled triangle -->
<path d="M 320,300 L 320,362" fill="none" stroke="#15694e" stroke-width="2.4"/>
<path d="M 320,372 L 314,358 L 326,358 Z" fill="#15694e"/>

<!-- Inhibition: solid stem + perpendicular blunt T-bar 5 px off target -->
<path d="M 120,480 L 120,336 L 195,336" fill="none" stroke="#b02a37" stroke-width="2.4"/>
<line x1="195" y1="327" x2="195" y2="345" stroke="#b02a37" stroke-width="3.0" stroke-linecap="round"/>
```

### 6. PTM Corner Badge & Stepped Pure-Vector Colorbar
- **PTM badge:** Rounded pill `<rect rx="10" fill="#fef08a" stroke="#a16207"/>` + bold `P` / `P:Tyr705` (amber), `Ub` (orange `#fed7aa`), `Ac` (green `#bbf7d0`), `Me` (purple `#e9d5ff`).
- **Colorbar legend:** 10–12 adjacent solid `<rect>` strips with crisp outer border + exact min/max numeric endpoints and units (never rely on `<linearGradient>` alone when strict cross-renderer parity is needed).
