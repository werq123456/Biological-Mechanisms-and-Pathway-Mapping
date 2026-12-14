#!/usr/bin/env python3
"""SVG Source Inspector, Source-Preserving Editor, Multi-Panel Composer & Vector Renderer.

Subcommands:
  inspect     Inventory SVG dimensions, layers/groups, text runs, fonts, IDs, and asset refs.
  edit-text   Source-preserving surgical text edit inside one SVG element ID, verified by
              reverting the edit and proving canonical XML byte-identity.
  edit-attr   Source-preserving surgical attribute edit (e.g. fill, stroke, stroke-width)
              on one SVG element ID, with canonical XML revert verification.
  edit-batch  Apply a JSON array of text and/or attribute edits in one atomic pass with
              canonical XML revert verification.
  compose     Combine 2+ editable SVGs into one multi-panel figure (side-by-side or grid)
              with bold panel labels (A, B, ...) and collision-safe ID/url(#...)/href prefixing.
  render      Convert SVG to a verified 1-page vector PDF (inkscape -> rsvg-convert ->
              cairosvg -> pymupdf) and rasterize an RGB PNG at requested DPI/width.
"""

from __future__ import annotations

import argparse
from collections import Counter
import hashlib
import io
import json
import math
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
from urllib.parse import unquote, urlsplit

try:
    import pymupdf as fitz
except ImportError:
    try:
        import fitz
    except ImportError:
        fitz = None

SVG = "http://www.w3.org/2000/svg"
INK = "http://www.inkscape.org/namespaces/inkscape"
XLINK_NS = "http://www.w3.org/1999/xlink"
XLINK_HREF = f"{{{XLINK_NS}}}href"
URLS = re.compile(r"url\(\s*['\"]?([^'\"\s)]+)", re.I)
CSS_LENGTH = re.compile(r"([0-9]+(?:\.[0-9]*)?|\.[0-9]+)\s*(px|pt|in|mm|cm)?\Z")
STANDARD_SVG_DTD = re.compile(
    rb'''<!DOCTYPE\s+svg\s+PUBLIC\s+["']-//W3C//DTD SVG 1\.1//EN["']\s+["']https?://www\.w3\.org/Graphics/SVG/1\.1/DTD/svg11\.dtd["']\s*>'''
)


def parser_for_svg():
    try:
        from lxml import etree
    except ImportError as err:
        raise ValueError("SVG inspection, editing, and composition require lxml") from err
    return etree, etree.XMLParser(
        remove_blank_text=False,
        remove_comments=False,
        remove_pis=False,
        strip_cdata=False,
        resolve_entities=False,
        load_dtd=False,
        no_network=True,
    )


def read_svg(path: Path):
    _, parser = parser_for_svg()
    raw = path.read_bytes()
    tree = parser_for_svg()[0].parse(io.BytesIO(raw), parser)
    if tree.getroot().tag != f"{{{SVG}}}svg":
        raise ValueError(f"{path}: expected root <svg> element")
    if tree.docinfo.doctype and not STANDARD_SVG_DTD.search(raw):
        raise ValueError("Custom SVG DTDs are not permitted in offline editing")
    return raw, tree


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def parse_px(raw: str | None, fallback: float = 800.0) -> float:
    if not raw:
        return fallback
    m = CSS_LENGTH.fullmatch(raw.strip())
    if not m:
        return fallback
    val = float(m.group(1))
    unit = (m.group(2) or "px").lower()
    factors = {"px": 1.0, "pt": 96.0 / 72.0, "in": 96.0, "cm": 96.0 / 2.54, "mm": 96.0 / 25.4}
    return val * factors.get(unit, 1.0)


def svg_dims_px(root) -> tuple[float, float, tuple[float, float, float, float]]:
    vb = root.get("viewBox")
    if vb:
        nums = [float(x) for x in re.split(r"[\s,]+", vb.strip()) if x]
        if len(nums) == 4 and nums[2] > 0 and nums[3] > 0:
            w = parse_px(root.get("width"), nums[2])
            h = parse_px(root.get("height"), nums[3])
            return w, h, (nums[0], nums[1], nums[2], nums[3])
    w = parse_px(root.get("width"), 800.0)
    h = parse_px(root.get("height"), 600.0)
    return w, h, (0.0, 0.0, w, h)


def svg_inventory(path: Path, tree) -> dict:
    root = tree.getroot()
    names: Counter = Counter()
    ids: list[str] = []
    layers = []
    texts = []
    fonts = set()
    local = set()
    external = set()
    unresolved = set()
    internal_refs = set()
    active_content = []
    filters_found = 0

    for e in root.iter():
        if not isinstance(e.tag, str):
            continue
        tag = e.tag.rsplit("}", 1)[-1]
        names[tag] += 1
        if tag == "filter":
            filters_found += 1
        eid = e.get("id")
        if eid:
            ids.append(eid)
        if e.get(f"{{{INK}}}groupmode") == "layer" or (tag == "g" and eid):
            layers.append({"id": eid, "label": e.get(f"{{{INK}}}label")})
        if tag in {"text", "tspan"}:
            t = "".join(e.itertext()).strip()
            if t:
                texts.append({"id": eid, "text": t})
        if tag in {"script", "foreignObject"} or any(k.lower().startswith("on") for k in e.attrib):
            active_content.append(tag)
        if e.get("font-family"):
            fonts.add(e.get("font-family"))
        refs = [e.get("href") or e.get(XLINK_HREF)]
        refs.extend(ref for v in e.attrib.values() for ref in URLS.findall(v))
        if tag == "style" and e.text:
            refs.extend(URLS.findall(e.text))
            if "@import" in e.text:
                active_content.append("CSS @import")
        for ref in filter(None, refs):
            rp = urlsplit(ref)
            if ref.startswith("#"):
                internal_refs.add(ref[1:])
            elif rp.scheme == "data":
                continue
            elif rp.scheme or rp.netloc or ref.startswith(("/", "\\")):
                external.add(ref)
            else:
                target = path.parent / unquote(rp.path)
                local.add(ref)
                if not target.is_file():
                    unresolved.add(ref)

    return {
        "path": str(path),
        "sha256": sha(path),
        "width": root.get("width"),
        "height": root.get("height"),
        "viewBox": root.get("viewBox"),
        "element_counts": dict(sorted(names.items())),
        "filter_elements": filters_found,
        "groups": layers,
        "text": texts,
        "declared_font_families": sorted(fonts),
        "local_assets": sorted(local),
        "unresolved_assets": sorted(unresolved),
        "external_assets": sorted(external),
        "active_content": sorted(set(active_content)),
        "unresolved_fragment_ids": sorted(internal_refs - set(ids)),
        "duplicate_ids": sorted(k for k, c in Counter(ids).items() if c > 1),
    }


def apply_single_text_edit(root, container_id: str, before: str, after: str, substring: bool = False):
    containers = root.xpath("//*[@id=$value]", value=container_id)
    if len(containers) != 1:
        raise ValueError(f"Expected exactly one SVG element with id={container_id!r}, found {len(containers)}")
    if not before:
        raise ValueError("Source text --before must be nonempty")
    if before == after:
        raise ValueError("Edit is a no-op (--before == --after)")
    native_text = {f"{{{SVG}}}text", f"{{{SVG}}}tspan"}
    elements = list(containers[0].iter())
    matches = []
    for pos, el in enumerate(elements):
        field_text = "text" if el.tag in native_text else None
        field_tail = "tail" if substring and pos and el.getparent().tag in native_text else None
        for fld in (field_text, field_tail):
            if fld is None:
                continue
            run = getattr(el, fld)
            cnt = (run or "").count(before) if substring else int(run == before)
            matches.extend([(pos, fld, run)] * cnt)
    if len(matches) != 1:
        mode = "literal substring" if substring else "exact text segment"
        raise ValueError(f"Expected 1 {mode} {before!r} under id={container_id!r}; found {len(matches)}")
    pos, fld, orig_run = matches[0]
    new_run = orig_run.replace(before, after, 1) if substring else after
    setattr(elements[pos], fld, new_run)
    return {
        "op": "text",
        "svg_id": container_id,
        "pos": pos,
        "field": fld,
        "orig_run": orig_run,
        "new_run": new_run,
        "old_text": before,
        "new_text": after,
        "substring": substring,
    }


def apply_single_attr_edit(root, target_id: str, attr_name: str, after: str, before: str | None = None):
    hits = root.xpath("//*[@id=$value]", value=target_id)
    if len(hits) != 1:
        raise ValueError(f"Expected exactly one SVG element with id={target_id!r}, found {len(hits)}")
    el = hits[0]
    had_attr = attr_name in el.attrib
    orig_val = el.get(attr_name)
    if before is not None and orig_val != before:
        raise ValueError(f"Element {target_id!r} attribute {attr_name!r} is {orig_val!r}, expected {before!r}")
    if orig_val == after:
        raise ValueError(f"Attribute edit on {target_id!r}@{attr_name} is a no-op")
    el.set(attr_name, after)
    return {
        "op": "attr",
        "svg_id": target_id,
        "attr": attr_name,
        "had_attr": had_attr,
        "orig_val": orig_val,
        "new_val": after,
    }


def run_verified_edits(path: Path, destination: Path, edit_specs: list[dict]) -> dict:
    """Apply 1+ text/attr edits and verify that reverting them recovers canonical XML identically."""
    etree, parser = parser_for_svg()
    raw, tree = read_svg(path)
    root = tree.getroot()
    canonical_before = etree.tostring(root, method="c14n")

    applied = []
    for spec in edit_specs:
        kind = spec.get("op", "text")
        if kind == "text":
            applied.append(apply_single_text_edit(
                root, spec["id"], spec["before"], spec["after"], bool(spec.get("substring", False))
            ))
        elif kind == "attr":
            applied.append(apply_single_attr_edit(
                root, spec["id"], spec["attr"], spec["after"], spec.get("before")
            ))
        else:
            raise ValueError(f"Unsupported edit op {kind!r}")

    output = etree.tostring(
        tree,
        encoding=tree.docinfo.encoding or "UTF-8",
        xml_declaration=raw.lstrip(b"\xef\xbb\xbf").startswith(b"<?xml"),
        pretty_print=False,
    )

    # Round-trip revert verification: revert in reverse order and assert exact C14N identity!
    rt = etree.parse(io.BytesIO(output), parser)
    rt_root = rt.getroot()
    for rec in reversed(applied):
        node = rt_root.xpath("//*[@id=$value]", value=rec["svg_id"])[0]
        if rec["op"] == "text":
            el = list(node.iter())[rec["pos"]]
            if (getattr(el, rec["field"]) or "") != rec["new_run"]:
                raise ValueError(f"Serialized text edit on {rec['svg_id']} failed round-trip check")
            setattr(el, rec["field"], rec["orig_run"])
        else:
            if node.get(rec["attr"]) != rec["new_val"]:
                raise ValueError(f"Serialized attr edit on {rec['svg_id']}@{rec['attr']} failed round-trip check")
            if rec["had_attr"]:
                node.set(rec["attr"], rec["orig_val"])
            else:
                del node.attrib[rec["attr"]]

    if etree.tostring(rt_root, method="c14n") != canonical_before:
        raise ValueError("Unrelated SVG content changed during surgical edit")

    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_bytes(output)
    clean_records = [
        {k: v for k, v in rec.items() if k not in ("pos", "field", "orig_run", "new_run", "had_attr")}
        for rec in applied
    ]
    return {
        "source": str(path),
        "source_sha256": sha(path),
        "output": str(destination),
        "output_sha256": sha(destination),
        "edit_count": len(clean_records),
        "edits": clean_records,
        "other_xml_changes": False,
        "verification": "Canonical XML matched identically after reverting all requested edits.",
    }


def prefix_panel_ids(panel_root, prefix: str) -> None:
    """Safely namespace all IDs, url(#...), href/#..., and xlink:href/#... inside an embedded panel."""
    id_map: dict[str, str] = {}
    for el in panel_root.iter():
        if not isinstance(el.tag, str):
            continue
        eid = el.get("id")
        if eid:
            new_id = f"{prefix}_{eid}"
            id_map[eid] = new_id
            el.set("id", new_id)

    def rewrite_urls(text: str) -> str:
        def repl(m):
            target = m.group(1)
            if target.startswith("#") and target[1:] in id_map:
                return f"url(#{id_map[target[1:]]})"
            return m.group(0)
        return re.sub(r"url\(\s*['\"]?(#[^'\"\s)]+)['\"]?\s*\)", repl, text)

    for el in panel_root.iter():
        if not isinstance(el.tag, str):
            continue
        for k, v in list(el.attrib.items()):
            if k in ("href", XLINK_HREF) and v.startswith("#") and v[1:] in id_map:
                el.set(k, f"#{id_map[v[1:]]}")
            elif "url(" in v:
                el.set(k, rewrite_urls(v))
        if el.tag.rsplit("}", 1)[-1] == "style" and el.text and "url(" in el.text:
            el.text = rewrite_urls(el.text)


def compose_panels(panel_specs: list[tuple[str, Path]], destination: Path,
                   cols: int, gap: float, pad: float, title: str | None) -> dict:
    """Combine multiple editable SVGs into a single layered, editable multi-panel vector SVG."""
    etree, _ = parser_for_svg()
    loaded = []
    for idx, (label, path) in enumerate(panel_specs, start=1):
        _, tree = read_svg(path)
        p_root = tree.getroot()
        w, h, vb = svg_dims_px(p_root)
        loaded.append({"index": idx, "label": label, "path": path, "root": p_root, "w": w, "h": h, "vb": vb})

    n = len(loaded)
    cols = max(1, min(cols, n))
    rows = math.ceil(n / cols)
    # Compute uniform target height per row (matching heights cleanly when side-by-side!)
    row_heights = []
    col_widths = [0.0] * cols
    scaled = []
    for r in range(rows):
        row_items = loaded[r * cols:(r + 1) * cols]
        # Keep natural scale, capping extreme height differences by scaling shorter/taller panels gently only if >1.4x
        target_h = max(it["h"] for it in row_items)
        # Prefer median-like height to avoid blowing up charts
        min_h = min(it["h"] for it in row_items)
        if target_h > min_h * 1.35:
            target_h = min_h * 1.25
        row_heights.append(target_h)
        for c, it in enumerate(row_items):
            sc = target_h / it["h"]
            dw = it["w"] * sc
            dh = target_h
            col_widths[c] = max(col_widths[c], dw)
            scaled.append((r, c, it, dw, dh))

    header_h = 46.0 if title else 0.0
    label_band = 24.0
    total_w = pad * 2 + sum(col_widths) + gap * max(0, cols - 1)
    total_h = pad * 2 + header_h + sum(rh + label_band for rh in row_heights) + gap * max(0, rows - 1)

    nsmap = {None: SVG, "xlink": XLINK_NS, "inkscape": INK}
    out_root = etree.Element(f"{{{SVG}}}svg", nsmap=nsmap)
    out_root.set("width", f"{total_w:.2f}")
    out_root.set("height", f"{total_h:.2f}")
    out_root.set("viewBox", f"0 0 {total_w:.2f} {total_h:.2f}")

    bg = etree.SubElement(out_root, f"{{{SVG}}}rect")
    bg.attrib.update({"x": "0", "y": "0", "width": f"{total_w:.2f}", "height": f"{total_h:.2f}", "fill": "#ffffff"})

    if title:
        t_el = etree.SubElement(out_root, f"{{{SVG}}}text")
        t_el.attrib.update({
            "id": "figure-title", "x": f"{pad:.2f}", "y": f"{pad + 26:.2f}",
            "font-family": "DejaVu Sans, Liberation Sans, Arial, sans-serif",
            "font-size": "22", "font-weight": "700", "fill": "#0f172a",
        })
        t_el.text = title

    col_x = []
    cx = pad
    for cw in col_widths:
        col_x.append(cx)
        cx += cw + gap
    row_y = []
    cy = pad + header_h
    for rh in row_heights:
        row_y.append(cy)
        cy += rh + label_band + gap

    root_defs = etree.SubElement(out_root, f"{{{SVG}}}defs")
    placed_meta = []
    for r, c, it, dw, dh in scaled:
        px = col_x[c]
        py = row_y[r]
        prefix = f"p{it['index']}"
        p_root = it["root"]
        prefix_panel_ids(p_root, prefix)

        grp = etree.SubElement(out_root, f"{{{SVG}}}g")
        grp.set("id", f"panel-{it['label']}")
        grp.set(f"{{{INK}}}groupmode", "layer")
        grp.set(f"{{{INK}}}label", f"Panel {it['label']}")

        # Bold publication panel letter at top-left
        lbl = etree.SubElement(grp, f"{{{SVG}}}text")
        lbl.attrib.update({
            "id": f"panel-label-{it['label']}",
            "x": f"{px:.2f}", "y": f"{py + 18:.2f}",
            "font-family": "DejaVu Sans, Liberation Sans, Arial, sans-serif",
            "font-size": "20", "font-weight": "700", "fill": "#0f172a",
        })
        lbl.text = it["label"]

        # Use standard <g transform="..."> instead of nested <svg> so PyMuPDF, rsvg-convert,
        # CairoSVG, Inkscape, and browsers all position & scale every panel identically!
        vx, vy, vw, vh = it["vb"]
        sx = dw / vw
        sy = dh / vh
        clip_id = f"{prefix}_panel_clip"
        cp = etree.SubElement(root_defs, f"{{{SVG}}}clipPath")
        cp.set("id", clip_id)
        cp_rect = etree.SubElement(cp, f"{{{SVG}}}rect")
        cp_rect.attrib.update({
            "x": f"{px:.2f}", "y": f"{py + label_band:.2f}",
            "width": f"{dw:.2f}", "height": f"{dh:.2f}",
        })

        clip_grp = etree.SubElement(grp, f"{{{SVG}}}g")
        clip_grp.set("clip-path", f"url(#{clip_id})")
        tf_grp = etree.SubElement(clip_grp, f"{{{SVG}}}g")
        tf_grp.set("id", f"panel-content-{it['label']}")
        tf_parts = [f"translate({px:.4f},{py + label_band:.4f})", f"scale({sx:.6f},{sy:.6f})"]
        if abs(vx) > 1e-6 or abs(vy) > 1e-6:
            tf_parts.append(f"translate({-vx:.4f},{-vy:.4f})")
        tf_grp.set("transform", " ".join(tf_parts))

        for child in list(p_root):
            if not isinstance(child.tag, str):
                continue
            ctag = child.tag.rsplit("}", 1)[-1]
            if ctag == "defs":
                for dchild in list(child):
                    root_defs.append(dchild)
            elif ctag == "style":
                root_defs.append(child)
            elif ctag in ("metadata", "title", "desc"):
                continue
            else:
                tf_grp.append(child)

        placed_meta.append({
            "panel": it["label"],
            "source_svg": str(it["path"]),
            "source_sha256": sha(it["path"]),
            "box_px": [round(px, 2), round(py + label_band, 2), round(dw, 2), round(dh, 2)],
        })

    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_bytes(etree.tostring(out_root, encoding="UTF-8", xml_declaration=True, pretty_print=True))
    return {
        "output_svg": str(destination),
        "output_sha256": sha(destination),
        "canvas_px": [round(total_w, 2), round(total_h, 2)],
        "panels": placed_meta,
    }


def svg_for_pymupdf(source: Path) -> bytes:
    etree, _ = parser_for_svg()
    _, tree = read_svg(source)
    root = tree.getroot()
    w, h, vb = svg_dims_px(root)
    if "viewBox" not in root.attrib:
        root.set("viewBox", f"{vb[0]:g} {vb[1]:g} {vb[2]:g} {vb[3]:g}")
    root.set("width", f"{w * 0.75:g}pt")
    root.set("height", f"{h * 0.75:g}pt")
    return etree.tostring(root, encoding="UTF-8")


def convert_pdf(source: Path, target: Path, selected: str) -> tuple[str, list[str], str]:
    errors = []
    engines = [selected] if selected != "auto" else ["inkscape", "rsvg-convert", "cairosvg", "pymupdf"]
    for engine in engines:
        try:
            if engine == "inkscape":
                exe = shutil.which("inkscape")
                if not exe:
                    raise ValueError("inkscape not installed")
                job = subprocess.run(
                    [exe, str(source), "--export-type=pdf", f"--export-filename={target}"],
                    capture_output=True, text=True, timeout=75,
                )
                if job.returncode or not target.is_file():
                    raise ValueError(job.stderr.strip() or "inkscape produced no PDF")
                return "Inkscape", errors, job.stderr.strip()
            if engine == "rsvg-convert":
                exe = shutil.which("rsvg-convert")
                if not exe:
                    raise ValueError("rsvg-convert not installed")
                job = subprocess.run(
                    [exe, "-f", "pdf", "-o", str(target), str(source)],
                    capture_output=True, text=True, timeout=75,
                )
                if job.returncode or not target.is_file():
                    raise ValueError(job.stderr.strip() or "rsvg-convert produced no PDF")
                return "rsvg-convert", errors, job.stderr.strip()
            if engine == "cairosvg":
                import cairosvg
                cairosvg.svg2pdf(url=str(source), write_to=str(target), unsafe=False)
                return f"CairoSVG {cairosvg.__version__}", errors, ""
            if engine == "pymupdf":
                if fitz is None:
                    raise ValueError("PyMuPDF not installed")
                if svg_inventory(source, read_svg(source)[1])["local_assets"]:
                    raise ValueError("PyMuPDF requires embedded rather than linked local SVG assets")
                with fitz.open(stream=svg_for_pymupdf(source), filetype="svg") as doc:
                    target.write_bytes(doc.convert_to_pdf())
                return f"PyMuPDF {fitz.VersionBind}", errors, ""
        except (ImportError, OSError, ValueError, RuntimeError, subprocess.TimeoutExpired) as err:
            errors.append(f"{engine}: {err}")
    raise ValueError("No working SVG-to-PDF renderer: " + " | ".join(errors))


def is_blank_pixmap(pix) -> bool:
    samples = pix.samples
    if not samples:
        return True
    first = samples[0]
    if any(b != first for b in samples[::17]):
        return False
    return all(b == first for b in samples)


def render_svg(source: Path, output_stem: Path, dpi: int, width_px: float | None,
               engine: str, required: list[str]) -> dict:
    if fitz is None:
        raise ValueError("Rendering requires PyMuPDF for PDF inspection and PNG rasterization")
    _, tree = read_svg(source)
    inv = svg_inventory(source, tree)
    for key in ("unresolved_fragment_ids", "duplicate_ids"):
        if inv[key]:
            raise ValueError(f"{key}: {inv[key]}")
    if any(inv[f] for f in ("active_content", "external_assets", "unresolved_assets")):
        raise ValueError("Resolve linked/external assets and remove active content before export")
    output_stem.parent.mkdir(parents=True, exist_ok=True)
    pdf_path = output_stem.with_suffix(".pdf")
    png_path = output_stem.with_suffix(".png")
    with tempfile.TemporaryDirectory(dir=output_stem.parent) as tmp_dir:
        temp_pdf = Path(tmp_dir) / "figure.pdf"
        temp_png = Path(tmp_dir) / "figure.png"
        renderer, skipped, notes = convert_pdf(source, temp_pdf, engine)
        with fitz.open(str(temp_pdf)) as doc:
            if len(doc) != 1:
                raise ValueError(f"Expected 1-page PDF, got {len(doc)} pages")
            page = doc[0]
            scale = (width_px / page.rect.width) if width_px else (dpi / 72.0)
            if not math.isfinite(scale) or scale <= 0:
                raise ValueError("Invalid export scale")
            pix = page.get_pixmap(matrix=fitz.Matrix(scale, scale), alpha=False)
            eff_dpi = max(1, round(scale * 72))
            pix.set_dpi(eff_dpi, eff_dpi)
            if not page.get_contents() or is_blank_pixmap(pix):
                raise ValueError("Rendered figure appears blank")
            pix.save(str(temp_png))
            extracted = [" ".join(page.get_text(sort=ordered).split()) for ordered in (True, False)]
            phrase_checks = {
                phrase: any(" ".join(phrase.split()) in txt for txt in extracted)
                for phrase in required
            }
            missing_phrases = [p for p, ok in phrase_checks.items() if not ok]
            pdf_size = [round(page.rect.width, 3), round(page.rect.height, 3)]
            fonts = page.get_fonts()
            pdf_fonts = sorted({f[3] for f in fonts})
            embedded_fonts = sorted({f[3] for f in fonts if f[0] and doc.extract_font(f[0])[-1]})
            raster_images = len(page.get_images(full=True))
            vector_paths = len(page.get_drawings())
        reopened = fitz.Pixmap(str(temp_png))
        if (reopened.width, reopened.height) != (pix.width, pix.height) or reopened.samples_mv != pix.samples_mv:
            raise ValueError("PNG differs from the rendered PDF")
        temp_pdf.replace(pdf_path)
        temp_png.replace(png_path)
    with fitz.open(str(png_path)) as chk:
        if chk.page_count != 1:
            raise ValueError("Generated PNG could not be reopened")
    warnings = []
    if inv["filter_elements"] > 0:
        warnings.append(f"SVG contains {inv['filter_elements']} <filter> element(s); verify raster fidelity across renderers")
    if missing_phrases:
        warnings.append(f"Expected PDF text phrases not extracted cleanly: {missing_phrases}")
    return {
        "source_svg": str(source),
        "source_sha256": sha(source),
        "pdf": str(pdf_path),
        "pdf_sha256": sha(pdf_path),
        "png": str(png_path),
        "png_sha256": sha(png_path),
        "renderer": renderer,
        "renderer_fallbacks": skipped,
        "renderer_notes": notes,
        "pdf_points": pdf_size,
        "pdf_mm": [round(n*25.4/72, 3) for n in pdf_size],
        "png_matches_rendered_pdf": True,
        "pixel_size": [pix.width, pix.height],
        "effective_dpi": eff_dpi,
        "color_mode": "RGB",
        "pdf_fonts": pdf_fonts,
        "embedded_fonts": embedded_fonts,
        "vector_paths": vector_paths,
        "embedded_raster_images": raster_images,
        "text_checks": phrase_checks,
        "warnings": warnings,
        "verdict": "WARN" if warnings else "PASS",
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)

    p_ins = sub.add_parser("inspect")
    p_ins.add_argument("svg", type=Path)
    p_ins.add_argument("--report", type=Path, required=True)

    p_et = sub.add_parser("edit-text")
    p_et.add_argument("source", type=Path)
    p_et.add_argument("destination", type=Path)
    p_et.add_argument("--id", required=True)
    p_et.add_argument("--before", required=True)
    p_et.add_argument("--after", required=True)
    p_et.add_argument("--substring", action="store_true")
    p_et.add_argument("--report", type=Path, required=True)

    p_ea = sub.add_parser("edit-attr")
    p_ea.add_argument("source", type=Path)
    p_ea.add_argument("destination", type=Path)
    p_ea.add_argument("--id", required=True)
    p_ea.add_argument("--attr", required=True)
    p_ea.add_argument("--before", default=None)
    p_ea.add_argument("--after", required=True)
    p_ea.add_argument("--report", type=Path, required=True)

    p_eb = sub.add_parser("edit-batch")
    p_eb.add_argument("source", type=Path)
    p_eb.add_argument("edits_json", type=Path)
    p_eb.add_argument("destination", type=Path)
    p_eb.add_argument("--report", type=Path, required=True)

    p_cmp = sub.add_parser("compose")
    p_cmp.add_argument("--panel", action="append", required=True, metavar="LABEL=PATH",
                       help="Panel specification, e.g. --panel A=pathway.svg --panel B=chart.svg")
    p_cmp.add_argument("--out", type=Path, required=True)
    p_cmp.add_argument("--cols", type=int, default=2)
    p_cmp.add_argument("--gap", type=float, default=24.0)
    p_cmp.add_argument("--pad", type=float, default=20.0)
    p_cmp.add_argument("--title", default=None)
    p_cmp.add_argument("--report", type=Path, required=True)

    p_rnd = sub.add_parser("render")
    p_rnd.add_argument("svg", type=Path)
    p_rnd.add_argument("output_stem", type=Path)
    p_rnd.add_argument("--dpi", type=int, default=300)
    p_rnd.add_argument("--width-px", type=float, default=None)
    p_rnd.add_argument("--engine", choices=["auto", "inkscape", "rsvg-convert", "cairosvg", "pymupdf"], default="auto")
    p_rnd.add_argument("--expect-text", action="append", default=[])
    p_rnd.add_argument("--report", type=Path, required=True)

    args = parser.parse_args()
    try:
        if args.command == "inspect":
            _, tree = read_svg(args.svg)
            res = svg_inventory(args.svg, tree)
        elif args.command == "edit-text":
            res = run_verified_edits(args.source, args.destination, [{
                "op": "text", "id": args.id, "before": args.before, "after": args.after, "substring": args.substring,
            }])
        elif args.command == "edit-attr":
            res = run_verified_edits(args.source, args.destination, [{
                "op": "attr", "id": args.id, "attr": args.attr, "before": args.before, "after": args.after,
            }])
        elif args.command == "edit-batch":
            raw_edits = json.loads(args.edits_json.read_text(encoding="utf-8-sig"))
            specs = raw_edits["edits"] if isinstance(raw_edits, dict) else raw_edits
            res = run_verified_edits(args.source, args.destination, specs)
        elif args.command == "compose":
            panel_specs = []
            for item in args.panel:
                if "=" not in item:
                    raise ValueError(f"Panel {item!r} must use LABEL=PATH format")
                lbl, pth = item.split("=", 1)
                panel_specs.append((lbl.strip(), Path(pth.strip())))
            res = compose_panels(panel_specs, args.out, args.cols, args.gap, args.pad, args.title)
        else:
            res = render_svg(args.svg, args.output_stem, args.dpi, args.width_px, args.engine, args.expect_text)

        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(json.dumps(res, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print(json.dumps({
            "command": args.command,
            "report": str(args.report),
            "verdict": res.get("verdict"),
            "renderer": res.get("renderer"),
            "pixel_size": res.get("pixel_size"),
            "edit_count": res.get("edit_count"),
        }, ensure_ascii=False, indent=2))
        return 0
    except (ValueError, KeyError, TypeError, OSError, RuntimeError) as err:
        sys.stderr.write(f"artifact: {err}\n")
        return 1


if __name__ == "__main__":
    sys.exit(main())
