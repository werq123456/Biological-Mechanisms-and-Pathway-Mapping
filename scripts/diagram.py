#!/usr/bin/env python3
"""Pure-Vector Biological Mechanism & Pathway SVG Builder.

Renders an evidence-linked biological pathway specification into a layered,
100% pure-vector, editable SVG (ZERO SVG <filter>/<feDropShadow> effects for
identical crisp rendering across Inkscape, rsvg-convert, CairoSVG, and PyMuPDF).

Key biological features:
- Subcellular compartments with optional motif styles ('membrane' lipid bilayer,
  'nucleus' dashed double nuclear envelope, 'organelle', or default)
- 11 biological node kinds (gene, rna, protein, complex, receptor, ligand,
  metabolite, process, phenotype, cell, unknown) with explicit gene/species italics,
  optional sublabels, grouped complex member pills, and PTM state badges (P, Ub, Ac, Me)
- Zero label truncation: auto-expands boxes cleanly so full biological names & units fit
- 12 typed interaction semantics (activation arrow, inhibition blunt T-bar, undirected/
  directed binding, association, phosphorylation/dephosphorylation/ubiquitination/
  modification diamonds, transport, recruitment, conversion, unknown) with explicit
  vector dashed subpaths and automatic parallel/reciprocal edge offset separation
- Self-consistent quantitative encoding legends: node_color (diverging/sequential
  colorbar), node_size_scale, and edge_width scale + PTM & interaction keys.
"""

from __future__ import annotations

import argparse
from collections import defaultdict
from itertools import cycle
import json
import math
from pathlib import Path
import re
import sys
import unicodedata
import xml.etree.ElementTree as ET
from source_map import resolve, digest

SVG = "http://www.w3.org/2000/svg"
INK = "http://www.inkscape.org/namespaces/inkscape"
ET.register_namespace("", SVG)
ET.register_namespace("inkscape", INK)

VERSION = "2.0.0"
FONT = "DejaVu Sans, Liberation Sans, Arial, Helvetica, sans-serif"
ID = re.compile(r"[A-Za-z_][A-Za-z0-9_.-]*\Z")
COLOR = re.compile(r"#[a-fA-F0-9]{6}\Z")

# (fill, border, corner_radius) — colorblind-safe Okabe-Ito-inspired muted biological palette
NODE_STYLE = {
    "gene": ("#f3e8ff", "#6b3fa0", 4),
    "rna": ("#ede9fe", "#5b21b6", 20),
    "protein": ("#e6f2fa", "#1d5c8c", 12),
    "complex": ("#e4f5ef", "#1e6b58", 8),
    "receptor": ("#e0f4f5", "#0f6e78", 10),
    "ligand": ("#edf5dc", "#4e7328", 22),
    "metabolite": ("#fef3dc", "#9a5b13", 22),
    "process": ("#f1f5f9", "#475569", 6),
    "phenotype": ("#fdeceb", "#a63d33", 8),
    "cell": ("#f6efe8", "#7d5a3b", 22),
    "unknown": ("#ffffff", "#64748b", 6),
}

# (label, stroke_color, end_marker, dash_pattern)
RELATIONS = {
    "activation": ("Activation", "#15694e", "arrow", ""),
    "inhibition": ("Inhibition", "#b02a37", "bar", ""),
    "binding": ("Binding", "#335577", "none", ""),
    "association": ("Association", "#5b6778", "none", "4 4"),
    "phosphorylation": ("Phosphorylation", "#6f42c1", "diamond", ""),
    "dephosphorylation": ("Dephosphorylation", "#6f42c1", "diamond", "2 4"),
    "ubiquitination": ("Ubiquitination", "#8f5414", "diamond", "7 4"),
    "modification": ("Modification", "#6f42c1", "diamond", "7 4"),
    "transport": ("Transport / Translocation", "#0e6b85", "open", "8 4"),
    "recruitment": ("Recruitment", "#335577", "open", ""),
    "conversion": ("Conversion", "#475f78", "arrow", "10 3 2 3"),
    "unknown": ("Unresolved relationship", "#5b6778", "none", "2 5"),
}

PTM_COLORS = {
    "P": ("#fef08a", "#a16207", "#713f12"),      # Phosphorylation (amber/yellow)
    "Ub": ("#fed7aa", "#c2410c", "#7c2d12"),     # Ubiquitination (orange)
    "Ac": ("#bbf7d0", "#15803d", "#14532d"),     # Acetylation (green)
    "Me": ("#e9d5ff", "#7e22ce", "#581c87"),     # Methylation (purple)
    "Gly": ("#bae6fd", "#0369a1", "#0c4a6e"),    # Glycosylation (sky)
    "SUMO": ("#fecdd3", "#be123c", "#881337"),   # SUMOylation (rose)
}

COLOR_PALETTES = {
    "diverging": ("#2166ac", "#f7f7f7", "#b2182b"),
    "sequential": ("#eff6ff", "#60a5fa", "#1e3a8a"),
    "viridis_lite": ("#f7fcb9", "#41b6c4", "#253494"),
}


def need(ok: bool, message: str) -> None:
    if not ok:
        raise ValueError(message)


def number(value) -> bool:
    return type(value) in (float, int) and math.isfinite(value)


def parts(value, length: int) -> bool:
    return isinstance(value, list) and len(value) == length and all(map(number, value))


def indexed(items: list[dict], field: str) -> dict[str, dict]:
    result = {}
    for item in items:
        key = item["id"]
        need(isinstance(key, str) and bool(ID.fullmatch(key)), f"{field}: invalid ID {key!r}")
        need(key not in result, f"{field}: repeated ID {key}")
        result[key] = item
    return result


def hex_to_rgb(hx: str) -> tuple[int, int, int]:
    hx = hx.lstrip("#")
    return int(hx[0:2], 16), int(hx[2:4], 16), int(hx[4:6], 16)


def rgb_to_hex(rgb: tuple[int, int, int]) -> str:
    return f"#{rgb[0]:02x}{rgb[1]:02x}{rgb[2]:02x}"


def lerp_color(stops: tuple[str, ...], t: float) -> str:
    t = max(0.0, min(1.0, t))
    if len(stops) == 2:
        c0, c1 = hex_to_rgb(stops[0]), hex_to_rgb(stops[1])
        return rgb_to_hex(tuple(int(round(a + (b - a) * t)) for a, b in zip(c0, c1)))
    if t <= 0.5:
        c0, c1 = hex_to_rgb(stops[0]), hex_to_rgb(stops[1])
        u = t * 2.0
    else:
        c0, c1 = hex_to_rgb(stops[1]), hex_to_rgb(stops[2])
        u = (t - 0.5) * 2.0
    return rgb_to_hex(tuple(int(round(a + (b - a) * u)) for a, b in zip(c0, c1)))


def contrast_text(bg_hex: str) -> str:
    r, g, b = hex_to_rgb(bg_hex)
    channels = [v/255 for v in (r,g,b)]
    linear = [v/12.92 if v <= .04045 else ((v+.055)/1.055)**2.4 for v in channels]
    lum = sum(a*b for a,b in zip(linear, (.2126,.7152,.0722)))
    return "#ffffff" if lum < .179 else "#000000"


def xy_text_width(value: str, size: float) -> float:
    return sum(
        1.02 if unicodedata.east_asian_width(ch) in {"W", "F"}
        else 0.36 if ch in " .:,ilIj|!'"
        else 0.86 if ch in "MWmw"
        else 0.62
        for ch in value
    ) * size


def wrap_lines(raw_text: str, max_width: float, size: float) -> list[str]:
    lines: list[str] = []
    for paragraph in raw_text.split("\n"):
        if not paragraph.strip():
            lines.append("")
            continue
        cur = ""
        for word in paragraph.split():
            cand = f"{cur} {word}" if cur else word
            if cur and xy_text_width(cand, size) > max_width:
                lines.append(cur)
                cur = word
            else:
                cur = cand
        if cur:
            lines.append(cur)
    return lines or [raw_text]


def resolve_node_layout(node: dict, size_scale_factor: float, canvas_w: float, canvas_h: float, auto_size: bool):
    """Compute final (w, h, label_lines, font_size, sublabel_lines, fits) WITHOUT ever truncating text."""
    base_w, base_h = node.get("size", [150, 50])
    w = base_w * size_scale_factor
    h = base_h * size_scale_factor
    sub = (node.get("sublabel") or "").strip()
    members = node.get("members") or []
    pad_x = 24
    pad_y = 14

    chosen_lines = node["label"].split("\n")
    chosen_size = 15
    fits = False
    for sz in (15, 14, 13, 12):
        lines = wrap_lines(node["label"], max(60, w - pad_x), sz)
        max_lw = max(xy_text_width(ln, sz) for ln in lines)
        sub_h = (15 if sub else 0)
        mem_h = (28 if members else 0)
        need_h = len(lines) * (sz + 4) + sub_h + mem_h + pad_y
        if max_lw <= w - pad_x and need_h <= h:
            chosen_lines, chosen_size, fits = lines, sz, True
            break

    if not fits and auto_size:
        # Cleanly expand box rather than truncating biological names!
        sz = 13
        lines = wrap_lines(node["label"], max(w - pad_x, 180), sz)
        req_w = max(xy_text_width(ln, sz) for ln in lines) + pad_x + 6
        if sub:
            req_w = max(req_w, xy_text_width(sub, 11) + pad_x + 6)
        if members:
            pills_w = sum(xy_text_width(str(m), 11) + 18 for m in members) + 8 * max(0, len(members) - 1) + pad_x
            req_w = max(req_w, pills_w)
        sub_h = (16 if sub else 0)
        mem_h = (30 if members else 0)
        req_h = len(lines) * (sz + 4) + sub_h + mem_h + pad_y + 4
        cx, cy = node["at"]
        max_allowed_w = max(w, min(cx * 2 - 8, (canvas_w - cx) * 2 - 8))
        max_allowed_h = max(h, min(cy * 2 - 8, (canvas_h - cy) * 2 - 8))
        w = min(max(w, req_w), max_allowed_w)
        h = min(max(h, req_h), max_allowed_h)
        chosen_lines, chosen_size, fits = lines, sz, (req_w <= w + 1 and req_h <= h + 1)

    return round(w, 2), round(h, 2), chosen_lines, chosen_size, fits


def parse_color_stops(scale: dict) -> tuple[str, ...]:
    pal = scale.get("palette", "diverging")
    if isinstance(pal, list) and len(pal) in (2, 3) and all(isinstance(c, str) and COLOR.fullmatch(c) for c in pal):
        return tuple(pal)
    need(pal in COLOR_PALETTES, f"node_color palette must be one of {sorted(COLOR_PALETTES)} or 2-3 #rrggbb hex list")
    return COLOR_PALETTES[pal]


def color_at(scale, stops, value):
    lo, hi = scale["domain"]
    center = scale.get("center")
    if center is None and scale.get("palette", "diverging") == "diverging" and lo < 0 < hi:
        center = 0
    if center is None:
        t = (value-lo)/(hi-lo)
    else:
        need(number(center) and lo < center < hi and len(stops)==3, "Use an internal center with a three-stop palette")
        t = 0.5*(value-lo)/(center-lo) if value <= center else 0.5+0.5*(value-center)/(hi-center)
    return lerp_color(stops, t)


def validate(spec: dict):
    need(parts(spec.get("canvas"), 2), "Invalid canvas [width, height]")
    width, height = spec["canvas"]
    need(min(width, height) > 0, "Canvas width and height must be positive")
    need(bool(str(spec.get("title", "")).strip()), "Diagram title is empty")

    sources = indexed(spec.get("sources", []), "sources")
    nodes = indexed(spec.get("nodes", []), "nodes")
    edges = indexed(spec.get("edges", []), "edges")
    zones = indexed(spec.get("compartments", []), "compartments")
    need(bool(sources) and bool(nodes), "At least one source and one node are required")
    warnings: list[str] = []

    for src in sources.values():
        for key in ("file", "locator"):
            need(isinstance(src.get(key), str) and bool(src[key].strip()), f"{src['id']}: missing source {key}")

    for item in (*nodes.values(), *edges.values(), *zones.values()):
        refs = item.get("evidence", [])
        need(isinstance(refs, list) and all(ref in sources for ref in refs),
             f"{item['id']}: all evidence IDs must exist in sources")
        need(bool(refs) or bool(item.get("uncertainty")),
             f"{item['id']}: supply evidence IDs or an explicit uncertainty string")

    for zone in zones.values():
        need(isinstance(zone.get("label"), str), f"{zone['id']}: expected string label")
        need(parts(zone.get("box"), 4), f"{zone['id']}: invalid box [x,y,w,h]")
        x, y, zw, zh = zone["box"]
        need(zw > 0 and zh > 0 and x >= 0 and y >= 0 and x + zw <= width and y + zh <= height,
             f"{zone['id']}: compartment box exceeds canvas")
        need(bool(COLOR.fullmatch(zone.get("fill", "#f4f7fa"))), f"{zone['id']}: invalid fill hex")

    color_scale = spec.get("node_color")
    if color_scale:
        need(parts(color_scale.get("domain"), 2) and color_scale["domain"][0] < color_scale["domain"][1],
             "node_color requires domain [min, max] with min < max")
        parse_color_stops(color_scale)

    size_scale = spec.get("node_size_scale")
    if size_scale:
        need(parts(size_scale.get("domain"), 2) and size_scale["domain"][0] < size_scale["domain"][1],
             "node_size_scale requires domain [min, max]")
        need(parts(size_scale.get("range"), 2) and 0.5 <= size_scale["range"][0] < size_scale["range"][1] <= 2.2,
             "node_size_scale range must be [min_scale, max_scale] within 0.5..2.2")

    edge_scale = spec.get("edge_width")
    if edge_scale:
        need(parts(edge_scale.get("domain"), 2) and edge_scale["domain"][0] < edge_scale["domain"][1],
             "edge_width requires domain [min, max]")
        need(parts(edge_scale.get("range"), 2) and 0 < edge_scale["range"][0] < edge_scale["range"][1],
             "edge_width requires range [thin, thick]")

    for node in nodes.values():
        key = node["id"]
        need(node.get("kind") in NODE_STYLE, f"{key}: unknown node kind {node.get('kind')!r}")
        need(isinstance(node.get("label"), str) and bool(node["label"].strip()), f"{key}: empty label")
        need(parts(node.get("at"), 2) and parts(node.get("size", [150, 50]), 2), f"{key}: invalid at/size")
        x, y = node["at"]
        nw, nh = node.get("size", [150, 50])
        need(nw > 0 and nh > 0, f"{key}: node width/height must be positive")
        if not (nw / 2 <= x <= width - nw / 2 and nh / 2 <= y <= height - nh / 2):
            warnings.append(f"{key}: node extends close to or beyond canvas bounds [{width}, {height}]; adjust at/canvas if clipped")
        if "color_value" in node:
            need(bool(color_scale), f"{key}: color_value requires top-level node_color scale")
            lo, hi = color_scale["domain"]
            need(number(node["color_value"]) and lo <= node["color_value"] <= hi,
                 f"{key}: color_value {node['color_value']} outside node_color domain [{lo}, {hi}]")
        if "size_value" in node:
            need(bool(size_scale), f"{key}: size_value requires top-level node_size_scale")
            lo, hi = size_scale["domain"]
            need(number(node["size_value"]) and lo <= node["size_value"] <= hi,
                 f"{key}: size_value {node['size_value']} outside node_size_scale domain [{lo}, {hi}]")
        zone_id = node.get("compartment")
        if zone_id is not None:
            need(zone_id in zones, f"{key}: unknown compartment {zone_id!r}")
            zx, zy, zw, zh = zones[zone_id]["box"]
            if not (zx <= x <= zx + zw and zy <= y <= zy + zh):
                warnings.append(f"{key}: node center is outside assigned compartment {zone_id!r}")

    for edge in edges.values():
        key = edge["id"]
        need(edge.get("from") in nodes and edge.get("to") in nodes, f"{key}: unknown from/to node")
        need(edge.get("relation") in RELATIONS, f"{key}: unsupported relation {edge.get('relation')!r}")
        if "value" in edge:
            need(bool(edge_scale), f"{key}: value requires top-level edge_width scale")
            lo, hi = edge_scale["domain"]
            need(number(edge["value"]) and lo <= edge["value"] <= hi,
                 f"{key}: edge value {edge['value']} outside edge_width domain [{lo}, {hi}]")
        if "directed" in edge:
            need(type(edge["directed"]) is bool, f"{key}: directed must be a boolean")
            if edge["relation"] not in {"binding", "unknown", "association"}:
                need(edge["directed"], f"{key}: relation requires direction. Check the original source.")
        if edge["relation"] in {"unknown", "association"}:
            need(not edge.get("directed"), f"{key}: {edge['relation']} cannot set directed=true")
        for pt in edge.get("via", []):
            need(parts(pt, 2) and 0 <= pt[0] <= width and 0 <= pt[1] <= height, f"{key}: invalid waypoint {pt}")
        if "label_at" in edge:
            need(parts(edge["label_at"], 2), f"{key}: invalid label_at")
        if edge["from"] == edge["to"]:
            need(len(edge.get("via", [])) >= 2, f"{key}: self-loop needs at least 2 waypoints")

    return sources, nodes, edges, zones, warnings


def svg(parent, tag: str, text_val: str | None = None, **attrs):
    el = ET.SubElement(
        parent,
        f"{{{SVG}}}{tag}",
        {k.replace("_", "-"): str(v) for k, v in attrs.items() if v is not None},
    )
    if text_val is not None:
        el.text = text_val
    return el


def layer(root, label: str, key: str):
    el = svg(root, "g", id=f"layer-{key}")
    el.set(f"{{{INK}}}groupmode", "layer")
    el.set(f"{{{INK}}}label", label)
    return el


def evidence_layer(parent, prefix: str, obj: dict):
    grp = svg(parent, "g", id=f"{prefix}-{obj['id']}", data_evidence=" ".join(obj.get("evidence", [])))
    for field, locator in obj.get("_cell", {}).items():
        grp.set("data-source-"+field.replace("_", "-"), locator)
    svg(grp, "title", obj.get("label") or obj["id"])
    if obj.get("uncertainty"):
        svg(grp, "desc", obj["uncertainty"])
    return grp


def add_text(parent, x: float, y: float, label: str, size: float = 15, color: str = "#182b3a",
             anchor: str = "start", **attrs):
    return svg(
        parent, "text", label,
        x=f"{x:g}", y=f"{y:g}",
        font_family=FONT, font_size=f"{size:g}",
        fill=color, text_anchor=anchor, **attrs,
    )


def boundary(node: dict, size_xy: tuple[float, float], target: tuple[float, float]) -> tuple[float, float]:
    x, y = node["at"]
    w, h = size_xy
    dx, dy = target[0] - x, target[1] - y
    need(bool(dx or dy), f"{node['id']}: zero-length route; supply waypoints")
    scale = 1.0 / max(abs(dx) / (w / 2.0), abs(dy) / (h / 2.0))
    return x + dx * scale, y + dy * scale


def segment_hits_box(start, stop, cx: float, cy: float, w: float, h: float, margin: float = 3) -> bool:
    left, right = cx - w / 2 + margin, cx + w / 2 - margin
    top, bottom = cy - h / 2 + margin, cy + h / 2 - margin
    first, last = 0.0, 1.0
    for origin, end, low, high in zip(start, stop, (left, top), (right, bottom)):
        step = end - origin
        if step == 0:
            if origin < low or origin > high:
                return False
        else:
            limits = sorted(((low - origin) / step, (high - origin) / step))
            first, last = max(first, limits[0]), min(last, limits[1])
    return first <= last


def points_attr(points: list[tuple[float, float]]) -> str:
    return " ".join(f"{x:.2f},{y:.2f}" for x, y in points)


def route_points(source: dict, s_size, target: dict, t_size, via: list[tuple[float, float]], offset_px: float = 0.0):
    if offset_px and not via:
        ax, ay = source["at"]
        bx, by = target["at"]
        dx, dy = bx - ax, by - ay
        dist = math.hypot(dx, dy)
        if dist > 1e-6:
            nx, ny = -dy / dist, dx / dist
            mid = ((ax + bx) / 2.0 + nx * offset_px, (ay + by) / 2.0 + ny * offset_px)
            s_pt = boundary(source, s_size, mid)
            t_pt = boundary(target, t_size, mid)
            return [s_pt, mid, t_pt]
    start = boundary(source, s_size, via[0] if via else target["at"])
    stop = boundary(target, t_size, via[-1] if via else source["at"])
    return [start, *via, stop]


def route_crossings(route, obstacles, sizes, margin: float = 3) -> list[str]:
    return [
        node["id"] for node in obstacles
        if any(
            segment_hits_box(a, b, node["at"][0], node["at"][1], sizes[node["id"]][0], sizes[node["id"]][1], margin)
            for a, b in zip(route, route[1:])
        )
    ]


def box_at(x: float, y: float, w: float, h: float) -> dict:
    return {"at": (x + w / 2, y + h / 2), "size": (w, h)}


def lane_detour(source, target, obstacles, sizes, zones, bounds):
    ax, ay = source["at"]
    bx, by = target["at"]
    zone = zones.get(source.get("compartment"))
    left, top, width, height = zone["box"] if zone else (0, 0, *bounds)
    right, bottom = left + width, top + height
    if not all(left <= x <= right and top <= y <= bottom for x, y in (source["at"], target["at"])):
        return None
    foreign = []
    for other in zones.values():
        ox, oy, ow, oh = other["box"]
        if ox <= left and oy <= top and ox + ow >= right and oy + oh >= bottom:
            continue
        foreign.append((ox + ow / 2, oy + oh / 2, ow, oh))
    x_ch, y_ch = set(), set()
    for node in obstacles:
        nx, ny = node["at"]
        nw, nh = sizes[node["id"]]
        x_ch.update((nx - nw / 2 - 16, nx + nw / 2 + 16))
        y_ch.update((ny - nh / 2 - 16, ny + nh / 2 + 16))
    cands = []
    if ay != by:
        cands.extend([(x, ay), (x, by)] for x in sorted(x_ch) if left + 8 <= x <= right - 8 and x not in (ax, bx))
    if ax != bx:
        cands.extend([(ax, y), (bx, y)] for y in sorted(y_ch) if top + 8 <= y <= bottom - 8 and y not in (ay, by))
    clear = []
    sw, sh = sizes[source["id"]]
    tw, th = sizes[target["id"]]
    for via in cands:
        rt = route_points(source, (sw, sh), target, (tw, th), via)
        segs = list(zip(rt, rt[1:]))
        if any(a == b for a, b in segs):
            continue
        if (
            any(segment_hits_box(a, b, ax, ay, sw, sh) for a, b in segs[1:])
            or any(segment_hits_box(a, b, bx, by, tw, th) for a, b in segs[:-1])
            or route_crossings(rt, obstacles, sizes, margin=-4)
            or any(segment_hits_box(a, b, fx, fy, fw, fh, margin=1) for a, b in segs for fx, fy, fw, fh in foreign)
        ):
            continue
        clear.append((sum(math.dist(a, b) for a, b in segs), rt))
    return min(clear, key=lambda item: item[0])[1] if clear else None


def label_box(x: float, y: float, val: str) -> dict:
    half = xy_text_width(val, 12.5) / 2 + 6
    return box_at(x - half, y - 13, half * 2, 18)


def boxes_overlap(first: dict, second: dict) -> bool:
    return all(
        abs(a - b) < (w + h) / 2 + 3
        for a, b, w, h in zip(first["at"], second["at"], first["size"], second["size"])
    )


def label_position(val: str, route, occupied, routes, bounds, requested):
    width, height = bounds

    def clear(pt):
        bx = label_box(*pt, val)
        (x, y), (w, h) = bx["at"], bx["size"]
        return (
            w / 2 + 4 <= x <= width - w / 2 - 4
            and h / 2 + 4 <= y <= height - h / 2 - 4
            and not any(boxes_overlap(bx, obs) for obs in occupied)
            and not any(
                segment_hits_box(a, b, x, y, w, h, margin=-2)
                for path in routes
                for a, b in zip(path, path[1:])
            )
        )

    if requested is not None:
        return tuple(requested), clear(requested)
    segs = sorted(zip(route, route[1:]), key=lambda pair: -math.dist(*pair))
    for a, b in segs:
        dx, dy = b[0] - a[0], b[1] - a[1]
        length = math.hypot(dx, dy)
        if length < 1e-6:
            continue
        for frac in (0.5, 0.35, 0.65):
            for dist in (24, -24, 40, -40):
                px = a[0] + dx * frac + dy / length * dist
                py = a[1] + dy * frac - dx / length * dist + 4
                if clear((px, py)):
                    return (round(px, 2), round(py, 2)), True
    a, b = segs[0]
    return (round((a[0] + b[0]) / 2, 2), round((a[1] + b[1]) / 2 - 14, 2)), False


def dashed_path(points, pattern: str) -> str:
    lengths = cycle(map(float, pattern.split()))
    remaining = next(lengths)
    visible = True
    started = False
    cmds = []
    for a, b in zip(points, points[1:]):
        distance = math.dist(a, b)
        done = 0.0
        while distance - done > 1e-8:
            end = done + min(remaining, distance - done)
            if visible:
                if not started:
                    x, y = (p + (q - p) * done / distance for p, q in zip(a, b))
                    cmds.append(f"M{x:.2f},{y:.2f}")
                    started = True
                x, y = (p + (q - p) * end / distance for p, q in zip(a, b))
                cmds.append(f"L{x:.2f},{y:.2f}")
            remaining -= end - done
            done = end
            if remaining <= 1e-8:
                visible = not visible
                remaining = next(lengths)
                started = False
    return " ".join(cmds)


def dashed_rect_outline(x: float, y: float, w: float, h: float, pattern: str) -> str:
    pts = [(x, y), (x + w, y), (x + w, y + h), (x, y + h), (x, y)]
    return dashed_path(pts, pattern)


def draw_edge_line(parent, points, color: str, width: float, marker: str, dash: str) -> None:
    a, b = points[-2:]
    vx, vy = b[0] - a[0], b[1] - a[1]
    length = math.hypot(vx, vy)
    need(length > 1e-6, "Repeated final waypoint")
    ux, uy = vx / length, vy / length

    def offset(back: float, across: float) -> tuple[float, float]:
        return b[0] - ux * back - uy * across, b[1] - uy * back + ux * across

    size = min(length * 0.72, max(12.0, width * 2.7))
    half = size * 0.45
    gap = min(length * 0.22, max(5.5, width * 1.35)) if marker in {"bar", "diamond"} else min(length * 0.2, max(3.5, width * 0.9))
    trim = (gap + size) if marker == "diamond" else (gap if marker == "bar" else (size * 0.65 if marker == "arrow" else 0.0))
    body = [*points[:-1], offset(trim, 0)]
    if dash:
        svg(parent, "path", d=dashed_path(body, dash), data_dash_pattern=dash,
            fill="none", stroke=color, stroke_width=f"{width:g}", stroke_linejoin="round")
    else:
        svg(parent, "polyline", points=points_attr(body), fill="none", stroke=color,
            stroke_width=f"{width:g}", stroke_linecap="round", stroke_linejoin="round")
    if marker == "arrow":
        svg(parent, "polygon", points=points_attr([b, offset(size, half), offset(size, -half)]), fill=color)
    elif marker == "bar":
        # Crisp perpendicular blunt T-bar for biological inhibition
        bar_half = max(half * 1.3, 8.0)
        svg(parent, "polyline", points=points_attr([offset(gap, bar_half), offset(gap, -bar_half)]),
            fill="none", stroke=color, stroke_width=f"{max(width + 0.7, 3.0):g}", stroke_linecap="round")
    elif marker == "open":
        svg(parent, "polyline", points=points_attr([offset(size, half), b, offset(size, -half)]),
            fill="none", stroke=color, stroke_width=f"{max(width, 2.2):g}", stroke_linejoin="round", stroke_linecap="round")
    elif marker == "diamond":
        p0 = offset(gap, 0)
        p1 = offset(gap + size / 2, half)
        p2 = offset(gap + size, 0)
        p3 = offset(gap + size / 2, -half)
        d_str = f"M{p0[0]:.2f},{p0[1]:.2f} L{p1[0]:.2f},{p1[1]:.2f} L{p2[0]:.2f},{p2[1]:.2f} L{p3[0]:.2f},{p3[1]:.2f} Z"
        svg(parent, "path", d=d_str, stroke=color, stroke_width="1.8", stroke_linejoin="round", fill="#ffffff")


def draw_compartment(bg_layer, zone: dict) -> None:
    x, y, zw, zh = zone["box"]
    style = zone.get("style", "default")
    fill = zone.get("fill", "#f4f7fa")
    stroke = zone.get("stroke", "#b7c6d1")
    radius = zone.get("radius", 12)
    grp = evidence_layer(bg_layer, "compartment", zone)

    if style == "membrane":
        # Lipid bilayer pure-vector motif: soft band + crisp double phospholipid boundary lines
        svg(grp, "rect", x=x, y=y, width=zw, height=zh, rx=zone.get("radius", 6),
            fill=zone.get("fill", "#dceaf0"), stroke="none")
        svg(grp, "line", x1=x + 4, y1=y + 3, x2=x + zw - 4, y2=y + 3,
            stroke="#5a8da3", stroke_width="2.0")
        svg(grp, "line", x1=x + 4, y1=y + zh - 3, x2=x + zw - 4, y2=y + zh - 3,
            stroke="#5a8da3", stroke_width="2.0")
        # Subtle inner hydrophobic core dashed line
        svg(grp, "path", d=dashed_path([(x + 8, y + zh / 2), (x + zw - 8, y + zh / 2)], "5 6"),
            fill="none", stroke="#8cb4c7", stroke_width="1.0")
        add_text(grp, x + 14, y + zh / 2 + 4.5, zone["label"], 12.5, color="#254c5e", font_weight=700)
    elif style == "nucleus":
        # Double explicit-vector dashed nuclear envelope (crisp across Inkscape, rsvg, CairoSVG, PyMuPDF!)
        svg(grp, "rect", x=x, y=y, width=zw, height=zh, rx=8, fill=zone.get("fill", "#f3effb"), stroke="none")
        svg(grp, "path", d=dashed_rect_outline(x, y, zw, zh, "11 5"),
            fill="none", stroke="#7c5fb5", stroke_width="2.0", stroke_linecap="round")
        svg(grp, "path", d=dashed_rect_outline(x + 5, y + 5, zw - 10, zh - 10, "11 5"),
            fill="none", stroke="#b09ad6", stroke_width="1.2", stroke_linecap="round")
        add_text(grp, x + 18, y + 26, zone["label"], 14, color="#4c3575", font_weight=700)
    else:
        svg(grp, "rect", x=x, y=y, width=zw, height=zh, rx=radius,
            fill=fill, stroke=stroke, stroke_width="1.2")
        add_text(grp, x + 16, y + 24, zone["label"], 14, color="#334e68", font_weight=700)


def normalize_ptm(ptm) -> tuple[str, str]:
    if isinstance(ptm, str):
        return ptm.strip(), ""
    if isinstance(ptm, dict):
        return str(ptm.get("label", "P")).strip(), str(ptm.get("site", "")).strip()
    return "P", ""


def render(spec: dict, output: Path) -> dict:
    sources, nodes, edges, zones, warnings = validate(spec)
    w, h = float(spec["canvas"][0]), float(spec["canvas"][1])
    auto_size = spec.get("auto_size", True)
    color_scale = spec.get("node_color")
    size_scale = spec.get("node_size_scale")
    edge_scale = spec.get("edge_width")

    # Resolve node boxes first (auto-expanding if needed so NO biological label ever clips/truncates)
    resolved_nodes: dict[str, dict] = {}
    node_sizes: dict[str, tuple[float, float]] = {}
    for nid, node in nodes.items():
        scale_f = 1.0
        if size_scale and "size_value" in node:
            lo, hi = size_scale["domain"]
            r0, r1 = size_scale["range"]
            scale_f = r0 + (r1 - r0) * (node["size_value"] - lo) / (hi - lo)
        nw, nh, lines, fsz, fits = resolve_node_layout(node, scale_f, w, h, auto_size)
        if not fits:
            warnings.append(f"{nid}: label tight for canvas position; consider larger box or spacing")
        resolved_nodes[nid] = {"w": nw, "h": nh, "lines": lines, "font_size": fsz, "fits": fits}
        node_sizes[nid] = (nw, nh)

    # Check overlaps with resolved sizes
    node_list = list(nodes.values())
    for i, a in enumerate(node_list):
        ax, ay = a["at"]
        aw, ah = node_sizes[a["id"]]
        for b in node_list[i + 1:]:
            bx, by = b["at"]
            bw, bh = node_sizes[b["id"]]
            if abs(ax - bx) < (aw + bw) / 2 and abs(ay - by) < (ah + bh) / 2:
                warnings.append(f"{a['id']} / {b['id']}: overlapping node boxes")

    # Detect parallel / reciprocal edges without explicit via so we offset them cleanly!
    pair_groups: dict[tuple[str, str], list[str]] = defaultdict(list)
    for eid, e in edges.items():
        if "via" not in e:
            pair_key = tuple(sorted((e["from"], e["to"])))
            pair_groups[pair_key].append(eid)
    edge_offsets: dict[str, float] = {}
    for pair_key, eids in pair_groups.items():
        if len(eids) > 1:
            n_e = len(eids)
            for idx, eid in enumerate(eids):
                # Spread symmetric offsets (-14, +14, etc.)
                off = (idx - (n_e - 1) / 2.0) * 26.0
                # Flip sign if edge runs reversed relative to canonical pair_key so opposite directions separate!
                if (edges[eid]["from"], edges[eid]["to"]) != pair_key:
                    off = -off
                edge_offsets[eid] = off

    # Build XML tree (canvas height may expand slightly if legend overflows bottom margin)
    root = ET.Element(f"{{{SVG}}}svg", {
        "width": f"{w:g}",
        "height": f"{h:g}",
        "viewBox": f"0 0 {w:g} {h:g}",
        "role": "img",
        "aria-labelledby": "diagram-title",
    })
    svg(root, "title", spec["title"], id="diagram-title")
    svg(root, "metadata", f"biological-mechanism-pathway-mapping {VERSION}")

    bg = layer(root, "Page and compartments", "compartments")
    bg_rect = svg(bg, "rect", x=0, y=0, width=f"{w:g}", height=f"{h:g}", fill="#ffffff")
    for zone in zones.values():
        draw_compartment(bg, zone)

    interactions = layer(root, "Interactions", "interactions")
    edge_labels = []
    edge_geometry = {}
    drawn_routes = []
    for eid, edge in edges.items():
        src_node, dst_node = nodes[edge["from"]], nodes[edge["to"]]
        inner = [tuple(p) for p in edge.get("via", [])]
        route = route_points(
            src_node, node_sizes[src_node["id"]],
            dst_node, node_sizes[dst_node["id"]],
            inner, offset_px=edge_offsets.get(eid, 0.0),
        )
        need(all(a != b for a, b in zip(route, route[1:])), f"{eid}: repeated route point")
        obstacles = [nd for k, nd in nodes.items() if k not in {edge["from"], edge["to"]}]
        crossings = route_crossings(route, obstacles, node_sizes)
        detour = None
        same_lane = (
            src_node.get("compartment") == dst_node.get("compartment")
            and (src_node.get("compartment") or not zones)
        )
        if (
            crossings and same_lane and "via" not in edge
            and not edge.get("feedback") and edge["relation"] != "transport"
            and eid not in edge_offsets
        ):
            detour = lane_detour(src_node, dst_node, obstacles, node_sizes, zones, (w, h))
            if detour:
                route, crossings = detour, []
        for k in crossings:
            warnings.append(f"{eid}: route crosses node {k}; supply explicit via waypoints")
        if route in drawn_routes or list(reversed(route)) in drawn_routes:
            warnings.append(f"{eid}: route overlays an earlier edge; supply explicit via")
        drawn_routes.append(route)

        _, color, marker, dash = RELATIONS[edge["relation"]]
        if edge["relation"] == "binding":
            marker = "arrow" if edge.get("directed") else "none"
        stroke_w = 2.3
        if edge_scale and "value" in edge:
            lo, hi = edge_scale["domain"]
            thin, thick = edge_scale["range"]
            stroke_w = thin + (thick - thin) * (edge["value"] - lo) / (hi - lo)

        grp = evidence_layer(interactions, "edge", edge)
        grp.set("data-relation", edge["relation"])
        grp.set("data-end-mark", marker)
        if "value" in edge:
            grp.set("data-width-value", str(edge["value"]))
        grp.set("data-from", edge["from"])
        grp.set("data-to", edge["to"])
        draw_edge_line(grp, route, color, stroke_w, marker, dash)
        edge_geometry[eid] = {
            "svg_id": grp.get("id"),
            "route": [[round(p[0], 2), round(p[1], 2)] for p in route],
            "auto_detour": detour is not None,
            "parallel_offset_px": edge_offsets.get(eid, 0.0),
            "crossed_nodes": crossings,
            "end_mark": marker,
            "stroke_width": round(stroke_w, 2),
            "stroke_pattern": dash or None,
        }
        elabel = (edge.get("label") or "").strip()
        if edge.get("uncertainty"):
            elabel = f"{elabel} ?" if elabel else "?"
        if elabel:
            edge_labels.append((edge, route, elabel, color))

    entities = layer(root, "Entities", "entities")
    badges_layer = layer(root, "PTM badges", "badges")
    node_geometry = {}
    used_ptms: set[str] = set()
    color_stops = parse_color_stops(color_scale) if color_scale else None

    for nid, node in nodes.items():
        x, y = node["at"]
        rn = resolved_nodes[nid]
        nw, nh = rn["w"], rn["h"]
        fill, border, radius = NODE_STYLE[node["kind"]]
        text_color = "#182b3a"
        if color_scale and "color_value" in node and color_stops:
            lo, hi = color_scale["domain"]
            fill = color_at(color_scale, color_stops, node["color_value"])
            text_color = contrast_text(fill)
        elif color_scale:
            fill = "#ffffff"

        grp = evidence_layer(entities, "node", node)
        grp.set("data-kind", node["kind"])
        if node.get("compartment"):
            grp.set("data-compartment", node["compartment"])
        if color_scale and "color_value" not in node:
            grp.set("data-color-state", "unmeasured")
        if "color_value" in node:
            grp.set("data-color-value", str(node["color_value"]))
        if node.get("uncertainty"):
            svg(
                grp, "rect",
                x=f"{x - nw / 2:.2f}", y=f"{y - nh / 2:.2f}",
                width=f"{nw:.2f}", height=f"{nh:.2f}", rx=radius,
                fill=fill, stroke="none",
            )
            svg(
                grp, "path",
                d=dashed_rect_outline(x - nw / 2, y - nh / 2, nw, nh, "6 4"),
                fill="none", stroke=border, stroke_width="1.8", stroke_linecap="round",
            )
        else:
            svg(
                grp, "rect",
                x=f"{x - nw / 2:.2f}", y=f"{y - nh / 2:.2f}",
                width=f"{nw:.2f}", height=f"{nh:.2f}", rx=radius,
                fill=fill, stroke=border, stroke_width="1.8",
            )
        if node["kind"] == "complex":
            svg(
                grp, "rect",
                x=f"{x - nw / 2 + 4:.2f}", y=f"{y - nh / 2 + 4:.2f}",
                width=f"{nw - 8:.2f}", height=f"{nh - 8:.2f}", rx=max(2, radius - 2),
                fill="none", stroke=border, stroke_width="0.9",
            )

        lines = rn["lines"]
        fsz = rn["font_size"]
        sub = (node.get("sublabel") or "").strip()
        members = node.get("members") or []
        sub_h = 15 if sub else 0
        mem_h = 26 if members else 0
        block_h = len(lines) * (fsz + 4) + sub_h + mem_h
        cur_y = y - block_h / 2 + fsz * 0.85
        for ln in lines:
            add_text(
                grp, x, cur_y, ln, fsz, color=text_color, anchor="middle",
                font_weight=600, font_style="italic" if node.get("italic") else None,
            )
            cur_y += fsz + 4
        if sub:
            add_text(grp, x, cur_y + 1, sub, 11, color=("#e2e8f0" if text_color == "#ffffff" else "#475569"), anchor="middle")
            cur_y += 15
        if members:
            pill_widths = [xy_text_width(str(m), 10.5) + 14 for m in members]
            total_pw = sum(pill_widths) + 6 * max(0, len(members) - 1)
            px = x - total_pw / 2
            py = cur_y - 6
            for m, pw in zip(members, pill_widths):
                svg(grp, "rect", x=f"{px:.2f}", y=f"{py:.2f}", width=f"{pw:.2f}", height="19", rx="9",
                    fill="#ffffff", stroke=border, stroke_width="1.1")
                add_text(grp, px + pw / 2, py + 13.5, str(m), 10.5, color="#1e293b", anchor="middle", font_weight=600)
                px += pw + 6

        # PTM state badges (pure crisp vector pills at top-right corner of entity)
        ptms = node.get("ptms") or []
        if ptms:
            bx_right = x + nw / 2 + 4
            by_top = y - nh / 2 - 2
            for p_idx, raw_p in enumerate(ptms):
                plabel, psite = normalize_ptm(raw_p)
                used_ptms.add(plabel)
                bfill, bstroke, btxt = PTM_COLORS.get(plabel, ("#f1f5f9", "#475569", "#1e293b"))
                badge_txt = f"{plabel}:{psite}" if psite else plabel
                bw = max(22.0, xy_text_width(badge_txt, 10.5) + 12.0)
                bh = 20.0
                bx = bx_right - bw - p_idx * (bw + 4)
                by = by_top - bh / 2
                bgrp = svg(badges_layer, "g", id=f"ptm-{nid}-{p_idx + 1}", data_ptm=badge_txt, data_node=nid, data_evidence=" ".join(node.get("evidence", [])))
                svg(bgrp, "rect", x=f"{bx:.2f}", y=f"{by:.2f}", width=f"{bw:.2f}", height=f"{bh:.2f}", rx="10",
                    fill=bfill, stroke=bstroke, stroke_width="1.4")
                add_text(bgrp, bx + bw / 2, by + 13.8, badge_txt, 10.5, color=btxt, anchor="middle", font_weight=700)

        node_geometry[nid] = {
            "svg_id": grp.get("id"),
            "size": [nw, nh],
            "fill": fill,
            "label_lines": lines,
            "font_size": fsz,
            "label_fits_estimate": rn["fits"],
        }

    # Labels & Legend layer
    labels_layer = layer(root, "Labels and legend", "labels")
    add_text(labels_layer, 30, 44, spec["title"], 25, font_weight=700, id="display-title")
    if spec.get("subtitle"):
        add_text(labels_layer, 30, 68, spec["subtitle"], 13.5, color="#475569")

    occupied = [
        {"at": nodes[nid]["at"], "size": node_sizes[nid]}
        for nid in nodes
    ]
    occupied += [
        box_at(z["box"][0] + 12, z["box"][1] + 8, xy_text_width(z["label"], 14) + 10, 20)
        for z in zones.values()
    ]
    occupied.append(box_at(25, 18, xy_text_width(spec["title"], 25) + 12, 30))
    if spec.get("subtitle"):
        occupied.append(box_at(25, 52, xy_text_width(spec["subtitle"], 13.5) + 12, 22))

    for edge, route, elabel, color in edge_labels:
        pos, fits = label_position(elabel, route, occupied, drawn_routes, (w, h), edge.get("label_at"))
        lx, ly = pos
        if not fits:
            warnings.append(f"{edge['id']}: edge label close to another object; consider explicit label_at")
        occupied.append(label_box(lx, ly, elabel))
        half = xy_text_width(elabel, 12.5) / 2 + 6
        lgrp = evidence_layer(labels_layer, "label", edge)
        svg(lgrp, "rect", x=f"{lx - half:.2f}", y=f"{ly - 13:.2f}", width=f"{2 * half:.2f}", height="18", rx="4",
            fill="#ffffff", opacity="0.95", stroke="#e2e8f0", stroke_width="0.7")
        add_text(lgrp, lx, ly, elabel, 12.5, color=color, anchor="middle", font_weight=600)
        edge_geometry[edge["id"]].update(
            label_svg_id=lgrp.get("id"),
            label_position=[round(lx, 2), round(ly, 2)],
            label_clear_estimate=fits,
        )

    # Self-consistent Legend (Interactions + PTM badges + Node Colorbar + Edge Width Scale)
    if spec.get("legend", True):
        lx0, ly = spec.get("legend_at", [30, h - 78])
        lx = float(lx0)
        ly = float(ly)
        leg_grp = svg(labels_layer, "g", id="diagram-legend")
        add_text(leg_grp, lx, ly, spec.get("legend_title", "Key & Encodings"), 13.5, font_weight=700, color="#1e293b")
        ly += 22
        used_rels = {(e["relation"], e["relation"] == "binding" and bool(e.get("directed"))) for e in edges.values()}
        entries = []
        for rkey, (rlabel, rcol, rmark, rdash) in RELATIONS.items():
            for rel, directed in sorted(used_rels):
                if rel != rkey:
                    continue
                if rkey == "binding":
                    rmark = "arrow" if directed else "none"
                    rlabel = "Directed binding" if directed else "Binding (undirected)"
                entries.append((spec.get("relation_labels", {}).get(rel, rlabel), rcol, 2.3, rmark, rdash))
        if any(e.get("uncertainty") for e in edges.values()):
            entries.append((spec.get("uncertainty_label", "Uncertain / putative"), "#5b6778", 2.2, "question", ""))
        if edge_scale and any("value" in e for e in edges.values()):
            for val, wt in zip(edge_scale["domain"], edge_scale["range"]):
                entries.append((f"{edge_scale['label']}: {val:g}", "#475569", wt, "none", ""))

        for lbl, col, wt, mk, dsh in entries:
            ext = 62 + xy_text_width(lbl, 12.5)
            if lx + ext > w - 24 and lx > lx0:
                lx, ly = float(lx0), ly + 24
            if mk == "question":
                add_text(leg_grp, lx + 16, ly, "?", 14, color=col, anchor="middle", font_weight=700)
            else:
                draw_edge_line(leg_grp, [(lx, ly - 4), (lx + 32, ly - 4)], col, wt, mk, dsh)
            add_text(leg_grp, lx + 40, ly, lbl, 12.5, color="#1e293b")
            lx += ext

        # Row 2 (if PTM badges or node_color colorbar used)
        if used_ptms or (color_scale and color_stops):
            lx, ly = float(lx0), ly + 26
            for plabel in sorted(used_ptms):
                bfill, bstroke, btxt = PTM_COLORS.get(plabel, ("#f1f5f9", "#475569", "#1e293b"))
                desc = {"P": "Phosphorylation", "Ub": "Ubiquitination", "Ac": "Acetylation",
                        "Me": "Methylation", "Gly": "Glycosylation", "SUMO": "SUMOylation"}.get(plabel, plabel)
                bw = max(22.0, xy_text_width(plabel, 10) + 10)
                svg(leg_grp, "rect", x=f"{lx:.2f}", y=f"{ly - 14:.2f}", width=f"{bw:.2f}", height="18", rx="9",
                    fill=bfill, stroke=bstroke, stroke_width="1.3")
                add_text(leg_grp, lx + bw / 2, ly - 1.5, plabel, 10, color=btxt, anchor="middle", font_weight=700)
                add_text(leg_grp, lx + bw + 6, ly - 1, desc, 12, color="#1e293b")
                lx += bw + xy_text_width(desc, 12) + 24

            if color_scale and color_stops:
                if any("color_value" not in n for n in nodes.values()):
                    missing = color_scale.get("missing_label", "No value")
                    if lx + 50 + xy_text_width(missing,12) > w-24:
                        lx, ly = float(lx0), ly+26
                    svg(leg_grp, "rect", x=lx, y=ly-13, width=18, height=13, fill="#ffffff", stroke="#475569")
                    add_text(leg_grp, lx+24, ly-1, missing, 12)
                    lx += 48+xy_text_width(missing,12)
                clabel = color_scale.get("label", "Node value")
                lo, hi = color_scale["domain"]
                if lx + 260 + xy_text_width(clabel, 12) > w - 24 and lx > lx0:
                    lx, ly = float(lx0), ly + 26
                add_text(leg_grp, lx, ly - 1, f"{clabel}:", 12, color="#1e293b", font_weight=700)
                bx = lx + xy_text_width(f"{clabel}:", 12) + 10
                add_text(leg_grp, bx, ly - 1, f"{lo:g}", 11.5, color="#334155")
                bx += xy_text_width(f"{lo:g}", 11.5) + 6
                # Pure-vector stepped colorbar (12 crisp vector segments — zero SVG gradient compatibility issues!)
                n_steps = 12
                seg_w = 10.0
                for si in range(n_steps):
                    t = si / (n_steps - 1)
                    svg(leg_grp, "rect", x=f"{bx + si * seg_w:.2f}", y=f"{ly - 12:.2f}",
                        width=f"{seg_w + 0.4:.2f}", height="12", fill=color_at(color_scale, color_stops, lo+(hi-lo)*t), stroke="none")
                svg(leg_grp, "rect", x=f"{bx:.2f}", y=f"{ly - 12:.2f}",
                    width=f"{n_steps * seg_w:.2f}", height="12", fill="none", stroke="#64748b", stroke_width="0.8")
                add_text(leg_grp, bx + n_steps * seg_w + 6, ly - 1, f"{hi:g}", 11.5, color="#334155")
                center = color_scale.get("center", 0 if color_scale.get("palette","diverging")=="diverging" and lo<0<hi else None)
                if center is not None:
                    pivot = bx + n_steps*seg_w*(center-lo)/(hi-lo)
                    svg(leg_grp,"line",x1=pivot,x2=pivot,y1=ly-14,y2=ly+3,stroke="#334155")
                    add_text(leg_grp,pivot,ly+14,f"{center:g}",11,anchor="middle")
                    ly += 14

        # Auto-expand canvas height cleanly if legend reaches bottom margin (prevents legend clipping!)
        if ly + 22 > h:
            h = round(ly + 26, 2)
            root.set("height", f"{h:g}")
            root.set("viewBox", f"0 0 {w:g} {h:g}")
            bg_rect.set("height", f"{h:g}")

    output.parent.mkdir(parents=True, exist_ok=True)
    ET.indent(root, space="  ")
    ET.ElementTree(root).write(output, encoding="utf-8", xml_declaration=True)

    return {
        "generator": f"diagram.py {VERSION}",
        "input_id": spec.get("input_id"),
        "canvas": {"width": w, "height": h, "unit": "CSS px"},
        "sources": list(sources.values()),
        "elements": {
            "nodes": list(nodes.values()),
            "interactions": list(edges.values()),
            "compartments": list(zones.values()),
        },
        "encodings": {
            "node_color": color_scale,
            "node_size_scale": size_scale,
            "edge_width": edge_scale,
            "ptms_used": sorted(used_ptms),
        },
        "drawn_geometry": {"nodes": node_geometry, "interactions": edge_geometry},
        "layout_warnings": warnings,
        "source_svg": str(output),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("spec", type=Path)
    parser.add_argument("svg", type=Path)
    parser.add_argument("--report", type=Path, required=True)
    parser.add_argument("--export", action="store_true", help="Export PDF and PNG from the same SVG")
    parser.add_argument("--dpi", type=int, default=300)
    parser.add_argument("--width-px", type=int)
    args = parser.parse_args()
    if len({p.resolve() for p in (args.spec, args.svg, args.report)}) != 3:
        parser.error("spec, svg, and report must be distinct files")
    try:
        spec = json.loads(args.spec.read_text(encoding="utf-8-sig"))
        outputs = [args.svg, args.report]
        if args.export:
            outputs.extend(args.svg.with_suffix(ext) for ext in (".png", ".pdf"))
        reserved = {p.resolve() for p in outputs}
        if len(reserved) != len(outputs) or args.spec.resolve() in reserved:
            raise ValueError("Use distinct input and artifact paths")
        origin = resolve(spec, args.spec, reserved)
        report = render(spec, args.svg)
        report["source_checks"] = origin
        report["svg_sha256"] = digest(args.svg)
        report["layout_warnings"].extend(origin["warnings"])
        if args.export:
            from artifact import render_svg
            export = render_svg(args.svg, args.svg, args.dpi, args.width_px, "auto", [])
            report["export"] = export
            report["layout_warnings"].extend(export.get("warnings", []))
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print(json.dumps({
            "svg": str(args.svg),
            "report": str(args.report),
            "canvas": report["canvas"],
            "nodes": len(report["elements"]["nodes"]),
            "interactions": len(report["elements"]["interactions"]),
            "warnings": len(report["layout_warnings"]),
        }, ensure_ascii=False, indent=2))
        for w_msg in report["layout_warnings"]:
            print(f"warning: {w_msg}", file=sys.stderr)
        return 0
    except (ValueError, KeyError, TypeError, AttributeError, OSError) as err:
        sys.stderr.write(f"diagram: {err}\n")
        return 1


if __name__ == "__main__":
    sys.exit(main())
