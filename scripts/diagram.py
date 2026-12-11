#!/usr/bin/env python3
"""Render an evidence-linked mechanism graph as a layered, editable SVG."""

import argparse
from itertools import cycle
import json
import math
from pathlib import Path
import re
import sys
import unicodedata
import xml.etree.ElementTree as ET

SVG = "http://www.w3.org/2000/svg"
INK = "http://www.inkscape.org/namespaces/inkscape"
ET.register_namespace("", SVG)
ET.register_namespace("inkscape", INK)
VERSION = "1.1.0"
FONT = "DejaVu Sans, Noto Sans, sans-serif"
ID = re.compile(r"[A-Za-z_][A-Za-z0-9_.-]*\Z")
COLOR = re.compile(r"#[a-fA-F0-9]{6}\Z")
NODE_STYLE = {
    "gene": ("#f3e8ff", "#743899", 4),
    "rna": ("#f3e8ff", "#743899", 22),
    "protein": ("#e7f1fb", "#28618c", 12),
    "complex": ("#e5f5f0", "#286c5c", 4),
    "receptor": ("#e4f5f5", "#18717a", 8),
    "ligand": ("#eef4df", "#587238", 24),
    "metabolite": ("#fff3df", "#966019", 24),
    "process": ("#f3f4f6", "#576576", 6),
    "phenotype": ("#fff0ee", "#aa4b3e", 8),
    "cell": ("#f6f1ec", "#826044", 24),
    "unknown": ("#ffffff", "#607186", 6),
}
# Label, stroke, end marker, dash pattern. Color is redundant with shape/style.
RELATIONS = {
    "activation": ("Activation", "#17684f", "arrow", ""),
    "inhibition": ("Inhibition", "#a13c4a", "bar", ""),
    "binding": ("Binding", "#375776", "none", ""),
    "association": ("Association", "#586577", "none", "4 4"),
    "phosphorylation": ("Phosphorylation", "#775294", "diamond", ""),
    "dephosphorylation": ("Dephosphorylation", "#775294", "diamond", "2 4"),
    "ubiquitination": ("Ubiquitination", "#865827", "diamond", "7 4"),
    "modification": ("Modification", "#775294", "diamond", "7 4"),
    "transport": ("Transport", "#287188", "open", "8 4"),
    "recruitment": ("Recruitment", "#375776", "open", ""),
    "conversion": ("Conversion", "#4c6279", "arrow", "10 3 2 3"),
    "unknown": ("Unresolved relationship", "#586577", "none", "2 5"),
}


def need(ok, message):
    if not ok:
        raise ValueError(message)


def number(value):
    return type(value) in (float, int) and math.isfinite(value)


def parts(value, length):
    return isinstance(value, list) and len(value) == length and all(map(number, value))


def indexed(items, field):
    result = {}
    for item in items:
        key = item["id"]
        need(isinstance(key, str) and ID.fullmatch(key), f"{field}: invalid ID {key!r}")
        need(key not in result, f"{field}: repeated ID {key}")
        result[key] = item
    return result


def xy_text_width(value, size):
    return sum(
        1.0 if unicodedata.east_asian_width(char) in {"W", "F"}
        else 0.36 if char in " .:,ilIj|!"
        else 0.86 if char in "MWmw"
        else 0.61
        for char in value
    ) * size


def node_label(node):
    label = node["label"].split("\n")
    width, height = node.get("size", [140, 48])
    for size in range(16, 11, -1):
        lines = []
        for paragraph in label:
            line = ""
            for word in paragraph.split():
                candidate = f"{line} {word}" if line else word
                if line and xy_text_width(candidate, size) > width-24:
                    lines.append(line)
                    line = word
                else:
                    line = candidate
            lines.append(line)
        if (max(xy_text_width(line, size) for line in lines) <= width-24
                and len(lines)*(size+3) <= height-8):
            return lines, size, True
    return label, 16, False


def validate(spec):
    width, height = spec["canvas"]
    need(parts(spec["canvas"], 2) and min(width, height) > 0, "Invalid canvas")
    need(bool(spec["title"].strip()), "Diagram title is empty")
    sources = indexed(spec["sources"], "sources")
    nodes = indexed(spec["nodes"], "nodes")
    edges = indexed(spec["edges"], "edges")
    zones = indexed(spec.get("compartments", []), "compartments")
    need(sources and nodes, "At least one source and one node are required")
    warnings = []
    for source in sources.values():
        for key in ("file", "locator"):
            need(isinstance(source.get(key), str) and source[key].strip(),
                 f"{source['id']}: missing source {key}")
    for item in (*nodes.values(), *edges.values(), *zones.values()):
        refs = item.get("evidence", [])
        need(isinstance(refs, list) and all(ref in sources for ref in refs),
             f"{item['id']}: evidence references must resolve")
        need(refs or item.get("uncertainty"), f"{item['id']}: add evidence or an uncertainty")
    for zone in zones.values():
        need(isinstance(zone["label"], str), f"{zone['id']}: expected text label")
        need(parts(zone["box"], 4), f"{zone['id']}: invalid box")
        x, y, w, h = zone["box"]
        need(w > 0 and h > 0 and x >= 0 and y >= 0 and x+w <= width and y+h <= height,
             f"{zone['id']}: compartment is outside the canvas")
        need(COLOR.fullmatch(zone.get("fill", "#f4f7fa")), f"{zone['id']}: invalid fill")
    for node in nodes.values():
        key = node["id"]
        need(node["kind"] in NODE_STYLE, f"{key}: unknown node kind {node['kind']!r}")
        need(isinstance(node["label"], str) and node["label"].strip(), f"{key}: empty label")
        need(parts(node["at"], 2) and parts(node.get("size", [140, 48]), 2),
             f"{key}: invalid position or size")
        x, y = node["at"]
        w, h = node.get("size", [140, 48])
        need(w > 0 and h > 0 and w/2 <= x <= width-w/2 and h/2 <= y <= height-h/2,
             f"{key}: node is outside the canvas")
        zone_id = node.get("compartment")
        if zone_id is not None:
            need(zone_id in zones, f"{key}: unknown compartment {zone_id!r}")
            zx, zy, zw, zh = zones[zone_id]["box"]
            if not (zx <= x <= zx+zw and zy <= y <= zy+zh):
                warnings.append(f"{key}: node center is outside its assigned compartment")
    for edge in edges.values():
        key = edge["id"]
        need(edge["from"] in nodes and edge["to"] in nodes, f"{key}: unknown endpoint")
        need(edge["relation"] in RELATIONS, f"{key}: unsupported relation")
        if "value" in edge:
            need(spec.get("edge_width"), f"{key}: value needs a declared width mapping")
        if edge["relation"] in {"unknown", "association"}:
            need(not edge.get("directed"), f"{key}: relationship does not imply direction")
        for point in edge.get("via", []):
            need(parts(point, 2) and 0 <= point[0] <= width and 0 <= point[1] <= height,
                 f"{key}: invalid or out-of-bounds waypoint")
        if "label_at" in edge:
            need(parts(edge["label_at"], 2), f"{key}: invalid label position")
        if edge["from"] == edge["to"]:
            need(len(edge.get("via", [])) >= 2, f"{key}: a self-loop needs two waypoints")
    scale = spec.get("edge_width")
    if scale:
        domain, stroke = scale["domain"], scale["range"]
        need(parts(domain, 2) and domain[0] < domain[1], "Invalid width domain")
        need(parts(stroke, 2) and 0 < stroke[0] < stroke[1], "Invalid width range")
        for edge in edges.values():
            if "value" in edge:
                value = edge["value"]
                need(number(value) and domain[0] <= value <= domain[1],
                     f"{edge['id']}: width value falls outside the declared domain")
    for i, a in enumerate(nodes.values()):
        ax, ay = a["at"]
        aw, ah = a.get("size", [140, 48])
        for b in list(nodes.values())[i+1:]:
            bx, by = b["at"]
            bw, bh = b.get("size", [140, 48])
            if abs(ax-bx) < (aw+bw)/2 and abs(ay-by) < (ah+bh)/2:
                warnings.append(f"{a['id']} / {b['id']}: overlapping node boxes")
    return sources, nodes, edges, zones, warnings


def svg(parent, tag, text=None, **attrs):
    node = ET.SubElement(parent, f"{{{SVG}}}{tag}", {
        key.replace("_", "-"): str(value) for key, value in attrs.items() if value is not None
    })
    node.text = text
    return node


def layer(root, label, key):
    element = svg(root, "g", id=f"layer-{key}")
    element.set(f"{{{INK}}}groupmode", "layer")
    element.set(f"{{{INK}}}label", label)
    return element


def evidence_layer(parent, prefix, obj):
    group = svg(parent, "g", id=f"{prefix}-{obj['id']}",
                data_evidence=" ".join(obj.get("evidence", [])))
    svg(group, "title", obj.get("label") or obj["id"])
    if obj.get("uncertainty"):
        svg(group, "desc", obj["uncertainty"])
    return group


def text(parent, x, y, label, size=16, color="#182b3a", anchor="start", **attrs):
    return svg(parent, "text", label, x=x, y=y, font_family=FONT, font_size=size,
               fill=color, text_anchor=anchor, **attrs)


def boundary(node, target):
    x, y = node["at"]
    w, h = node.get("size", [140, 48])
    dx, dy = target[0]-x, target[1]-y
    need(dx or dy, f"{node['id']}: zero-length route; supply a waypoint")
    scale = 1 / max(abs(dx)/(w/2), abs(dy)/(h/2))
    return x + dx*scale, y + dy*scale


def segment_hits_box(start, stop, node, margin=3):
    """Test interior intersections without counting a harmless border touch."""
    cx, cy = node["at"]
    w, h = node.get("size", [140, 48])
    left, right = cx-w/2+margin, cx+w/2-margin
    top, bottom = cy-h/2+margin, cy+h/2-margin
    first, last = 0.0, 1.0
    for origin, end, low, high in zip(start, stop, (left, top), (right, bottom)):
        step = end - origin
        if step == 0:
            if origin < low or origin > high:
                return False
        else:
            limits = sorted(((low-origin)/step, (high-origin)/step))
            first, last = max(first, limits[0]), min(last, limits[1])
    return first <= last


def points_attr(points):
    return " ".join(f"{x:g},{y:g}" for x, y in points)


def route_points(source, target, via):
    start = boundary(source, via[0] if via else target["at"])
    stop = boundary(target, via[-1] if via else source["at"])
    return [start, *via, stop]


def route_crossings(route, obstacles, margin=3):
    return [node["id"] for node in obstacles if any(
        segment_hits_box(start, stop, node, margin)
        for start, stop in zip(route, route[1:])
    )]


def box_at(x, y, width, height):
    return {"at": (x+width/2, y+height/2), "size": (width, height)}


def lane_detour(source, target, obstacles, zones, bounds):
    ax, ay = source["at"]
    bx, by = target["at"]
    zone = zones.get(source.get("compartment"))
    left, top, width, height = zone["box"] if zone else (0, 0, *bounds)
    right, bottom = left+width, top+height
    if not all(left <= x <= right and top <= y <= bottom
               for x, y in (source["at"], target["at"])):
        return None

    # A detour is purely graphical. Keep it within the existing lane and do
    # not introduce crossings of foreign compartment boundaries.
    foreign_zones = []
    for other in zones.values():
        x, y, w, h = other["box"]
        if x <= left and y <= top and x+w >= right and y+h >= bottom:
            continue
        foreign_zones.append(box_at(x, y, w, h))
    x_channels = set()
    y_channels = set()
    for node in obstacles:
        x, y = node["at"]
        w, h = node.get("size", [140, 48])
        x_channels.update((x-w/2-14, x+w/2+14))
        y_channels.update((y-h/2-14, y+h/2+14))
    candidates = []
    if ay != by:
        candidates.extend([(x, ay), (x, by)] for x in sorted(x_channels)
                          if left+8 <= x <= right-8 and x not in (ax, bx))
    if ax != bx:
        candidates.extend([(ax, y), (bx, y)] for y in sorted(y_channels)
                          if top+8 <= y <= bottom-8 and y not in (ay, by))
    clear = []
    for via in candidates:
        route = route_points(source, target, via)
        segments = list(zip(route, route[1:]))
        if any(a == b for a, b in segments):
            continue
        # A bend inside either endpoint would send the edge back through it.
        if (any(segment_hits_box(a, b, source) for a, b in segments[1:])
                or any(segment_hits_box(a, b, target) for a, b in segments[:-1])
                or route_crossings(route, obstacles, margin=-4)
                or any(segment_hits_box(a, b, region, margin=1)
                       for a, b in segments for region in foreign_zones)):
            continue
        clear.append((sum(math.dist(a, b) for a, b in segments), route))
    return min(clear, key=lambda option: option[0])[1] if clear else None


def label_box(x, y, value):
    half = xy_text_width(value, 13)/2 + 5
    return box_at(x-half, y-13, half*2, 18)


def boxes_overlap(first, second):
    return all(abs(a-b) < (w+h)/2+3 for a, b, w, h in
               zip(first["at"], second["at"], first["size"], second["size"]))


def label_position(value, route, occupied, routes, bounds, requested):
    width, height = bounds

    def clear(point):
        box = label_box(*point, value)
        (x, y), (w, h) = box["at"], box["size"]
        return (w/2+4 <= x <= width-w/2-4 and h/2+4 <= y <= height-h/2-4
                and not any(boxes_overlap(box, obstacle) for obstacle in occupied)
                and not any(segment_hits_box(a, b, box, margin=-2)
                            for path in routes for a, b in zip(path, path[1:])))

    if requested is not None:
        return requested, clear(requested)
    segments = sorted(zip(route, route[1:]), key=lambda pair: -math.dist(*pair))
    for a, b in segments:
        dx, dy = b[0]-a[0], b[1]-a[1]
        length = math.hypot(dx, dy)
        for fraction in (0.5, 0.33, 0.67):
            for distance in (26, -25, 44, -43):
                x = a[0]+dx*fraction+dy/length*distance
                y = a[1]+dy*fraction-dx/length*distance+4
                if clear((x, y)):
                    return (x, y), True
    a, b = segments[0]
    return ((a[0]+b[0])/2, (a[1]+b[1])/2-16), False


def dashed_path(points, pattern):
    # Vector subpaths retain the stroke pattern in renderers that ignore
    # SVG stroke-dasharray. Continue each visible dash around a bend.
    lengths = cycle(map(float, pattern.split()))
    remaining = next(lengths)
    visible = True
    started = False
    commands = []
    for a, b in zip(points, points[1:]):
        distance = math.dist(a, b)
        done = 0.0
        while distance-done > 1e-8:
            end = done + min(remaining, distance-done)
            if visible:
                if not started:
                    x, y = (p+(q-p)*done/distance for p, q in zip(a, b))
                    commands.append(f"M{x:g},{y:g}")
                    started = True
                x, y = (p+(q-p)*end/distance for p, q in zip(a, b))
                commands.append(f"L{x:g},{y:g}")
            remaining -= end-done
            done = end
            if remaining <= 1e-8:
                visible = not visible
                remaining = next(lengths)
                started = False
    return " ".join(commands)


def line(parent, points, color, width, marker, dash):
    a, b = points[-2:]
    vx, vy = b[0]-a[0], b[1]-a[1]
    length = math.hypot(vx, vy)
    need(length, "Repeated final waypoint")
    ux, uy = vx/length, vy/length

    def offset(back, across):
        return b[0]-ux*back-uy*across, b[1]-uy*back+ux*across

    size = min(length*0.75, max(12, width*2.6))
    half = size*0.43
    gap = min(length*0.2, max(3.3, width*0.85))
    trim = gap + size if marker == "diamond" else gap if marker == "bar" else 0
    body = [*points[:-1], offset(trim, 0)]
    if dash:
        svg(parent, "path", d=dashed_path(body, dash), data_dash_pattern=dash,
            fill="none", stroke=color, stroke_width=width, stroke_linejoin="round")
    else:
        svg(parent, "polyline", points=points_attr(body), fill="none", stroke=color,
            stroke_width=width, stroke_linecap="round", stroke_linejoin="round")
    if marker == "arrow":
        svg(parent, "polygon", points=points_attr([b, offset(size, half), offset(size, -half)]),
            fill=color)
    elif marker in {"bar", "open"}:
        marker_points = [offset(gap, half), offset(gap, -half)] if marker == "bar" else [
            offset(size, half), b, offset(size, -half)]
        svg(parent, "polyline", points=points_attr(marker_points), fill="none",
            stroke=color, stroke_width=max(width, 2.2), stroke_linejoin="round")
    elif marker == "diamond":
        tip = offset(gap, 0)
        svg(parent, "polyline", points=points_attr([
            tip, offset(gap+size/2, half), offset(gap+size, 0),
            offset(gap+size/2, -half), tip,
        ]), stroke=color, stroke_width=1.7, fill="#ffffff")


def render(spec, output):
    sources, nodes, edges, zones, warnings = validate(spec)
    w, h = spec["canvas"]
    root = ET.Element(f"{{{SVG}}}svg", {
        "width": str(w), "height": str(h), "viewBox": f"0 0 {w} {h}", "role": "img",
        "aria-labelledby": "diagram-title",
    })
    svg(root, "title", spec["title"], id="diagram-title")
    svg(root, "metadata", f"mechanism-pathway-mapping {VERSION}")
    bg = layer(root, "Page and compartments", "compartments")
    svg(bg, "rect", x=0, y=0, width=w, height=h, fill="#ffffff")
    for zone in zones.values():
        x, y, zw, zh = zone["box"]
        group = evidence_layer(bg, "compartment", zone)
        svg(group, "rect", x=x, y=y, width=zw, height=zh, rx=zone.get("radius", 12),
            fill=zone.get("fill", "#f4f7fa"), stroke="#b7c6d1", stroke_width=1)
        text(group, x+16, y+25, zone["label"], 14, color="#36516a", font_weight=700)
    interactions = layer(root, "Interactions", "interactions")
    edge_labels = []
    edge_geometry = {}
    drawn_routes = []
    scale = spec.get("edge_width")
    for edge in edges.values():
        source, target = nodes[edge["from"]], nodes[edge["to"]]
        inner = [tuple(p) for p in edge.get("via", [])]
        route = route_points(source, target, inner)
        need(all(a != b for a, b in zip(route, route[1:])), f"{edge['id']}: repeated route point")
        obstacles = [node for key, node in nodes.items() if key not in {edge["from"], edge["to"]}]
        crossings = route_crossings(route, obstacles)
        detour = None
        same_lane = (source.get("compartment") == target.get("compartment")
                     and (source.get("compartment") or not zones))
        if (crossings and same_lane and "via" not in edge
                and not edge.get("feedback") and edge["relation"] != "transport"):
            detour = lane_detour(source, target, obstacles, zones, (w, h))
            if detour:
                route, crossings = detour, []
        for key in crossings:
            warnings.append(f"{edge['id']}: route crosses node {key}; set via to separate the relation")
        if route in drawn_routes or list(reversed(route)) in drawn_routes:
            warnings.append(f"{edge['id']}: route overlays an earlier edge; separate it with via")
        drawn_routes.append(route)
        _, color, marker, dash = RELATIONS[edge["relation"]]
        if edge["relation"] == "binding":
            marker = "arrow" if edge.get("directed") else "none"
        stroke = 2.2
        if scale and "value" in edge:
            lo, hi = scale["domain"]
            thin, thick = scale["range"]
            stroke = thin + (thick-thin)*(edge["value"]-lo)/(hi-lo)
        group = evidence_layer(interactions, "edge", edge)
        group.set("data-relation", edge["relation"])
        group.set("data-from", edge["from"])
        group.set("data-to", edge["to"])
        line(group, route, color, stroke, marker, dash)
        edge_geometry[edge["id"]] = {
            "svg_id": group.get("id"), "route": route, "auto_detour": detour is not None,
            "crossed_nodes": crossings, "end_mark": marker, "stroke_width": stroke,
            "stroke_pattern": dash or None,
        }
        label = edge.get("label", "")
        if edge.get("uncertainty"):
            label = f"{label} ?" if label else "?"
        if label:
            edge_labels.append((edge, route, label, color))
    entities = layer(root, "Entities", "entities")
    node_geometry = {}
    for node in nodes.values():
        x, y = node["at"]
        nw, nh = node.get("size", [140, 48])
        fill, border, radius = NODE_STYLE[node["kind"]]
        group = evidence_layer(entities, "node", node)
        group.set("data-kind", node["kind"])
        svg(group, "rect", x=x-nw/2, y=y-nh/2, width=nw, height=nh, rx=radius,
            fill=fill, stroke=border, stroke_width=1.7,
            stroke_dasharray="4 3" if node.get("uncertainty") else None)
        if node["kind"] == "complex":
            svg(group, "rect", x=x-nw/2+4, y=y-nh/2+4, width=nw-8, height=nh-8, rx=radius,
                fill="none", stroke=border, stroke_width=0.7)
        labels, size, fits = node_label(node)
        if not fits:
            warnings.append(f"{node['id']}: full label cannot fit; widen or deepen the node")
        node_geometry[node["id"]] = {
            "svg_id": group.get("id"), "label_lines": labels, "font_size": size,
            "label_fits_estimate": fits,
        }
        for i, label in enumerate(labels):
            text(group, x, y+size*0.31+(i-(len(labels)-1)/2)*(size+3), label, size, anchor="middle",
                 font_weight=600, font_style="italic" if node.get("italic") else None)
    labels = layer(root, "Labels and legend", "labels")
    text(labels, 30, 46, spec["title"], 28, font_weight=700, id="display-title")
    if spec.get("subtitle"):
        text(labels, 30, 72, spec["subtitle"], 14, color="#476078")
    occupied = [dict(node, size=node.get("size", [140, 48])) for node in nodes.values()]
    occupied += [box_at(x+12, y+9, xy_text_width(zone["label"], 14)+10, 20)
                 for zone in zones.values() for x, y, _, _ in [zone["box"]]]
    occupied.append(box_at(25, 22, xy_text_width(spec["title"], 28)+10, 30))
    if spec.get("subtitle"):
        occupied.append(box_at(25, 56, xy_text_width(spec["subtitle"], 14)+10, 22))
    for edge, route, label, color in edge_labels:
        position, fits = label_position(label, route, occupied, drawn_routes, (w, h), edge.get("label_at"))
        x, y = position
        if not fits:
            warnings.append(f"{edge['id']}: label may cover an edge or object; adjust label_at")
        occupied.append(label_box(x, y, label))
        half = xy_text_width(label, 13)/2 + 5
        group = evidence_layer(labels, "label", edge)
        svg(group, "rect", x=x-half, y=y-13, width=2*half, height=18, rx=3,
            fill="#ffffff", opacity=0.96)
        text(group, x, y, label, 13, color, "middle")
        edge_geometry[edge["id"]].update(label_svg_id=group.get("id"), label_position=position,
                                          label_clear_estimate=fits)
    used_relations = {(e["relation"], e["relation"] == "binding" and bool(e.get("directed")))
                      for e in edges.values()}
    if spec.get("legend", True):
        x, y = spec.get("legend_at", [30, h-65])
        x0 = x
        text(labels, x, y, spec.get("legend_title", "Interaction key"), 14, font_weight=700)
        y += 24
        entries = []
        for key, (label, color, marker, dash) in RELATIONS.items():
            for relation, directed in sorted(used_relations):
                if relation != key:
                    continue
                if key == "binding":
                    marker = "arrow" if directed else "none"
                    label = "Directed binding" if directed else "Binding"
                entries.append((spec.get("relation_labels", {}).get(relation, label),
                                color, 2.2, marker, dash))
        if any(edge.get("uncertainty") for edge in edges.values()):
            entries.append((spec.get("uncertainty_label", "Uncertain relationship"),
                            "#586577", 2.2, "question", ""))
        if scale and any("value" in edge for edge in edges.values()):
            for value, weight in zip(scale["domain"], scale["range"]):
                entries.append((f"{scale['label']} {value:g}", "#455a6c", weight, "none", ""))
        for label, color, weight, marker, dash in entries:
            extent = 66+xy_text_width(label, 13)
            if x+extent > w-24 and x > x0:
                x, y = x0, y+25
            if marker == "question":
                text(labels, x+16, y, "?", 14, color, "middle", font_weight=700)
            else:
                line(labels, [(x, y-4), (x+32, y-4)], color, weight, marker, dash)
            text(labels, x+42, y, label, 13)
            x += extent
        if y > h-12:
            warnings.append("Legend exceeds the bottom margin; move it upward or enlarge the canvas")
    output.parent.mkdir(parents=True, exist_ok=True)
    ET.indent(root, space="  ")
    ET.ElementTree(root).write(output, encoding="utf-8", xml_declaration=True)
    return {
        "generator": f"diagram.py {VERSION}",
        "input_id": spec.get("input_id"),
        "canvas": {"width": w, "height": h, "unit": "CSS px"},
        "sources": list(sources.values()),
        "elements": {
            "nodes": list(nodes.values()), "interactions": list(edges.values()),
            "compartments": list(zones.values()),
        },
        "edge_width": scale,
        "drawn_geometry": {"nodes": node_geometry, "interactions": edge_geometry},
        "layout_warnings": warnings,
        "source_svg": str(output),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("spec", type=Path)
    parser.add_argument("svg", type=Path)
    parser.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()
    if len({p.resolve() for p in (args.spec, args.svg, args.report)}) != 3:
        parser.error("spec, SVG and report must be separate files")
    try:
        spec = json.loads(args.spec.read_text(encoding="utf-8-sig"))
        report = render(spec, args.svg)
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(json.dumps(report, indent=2, ensure_ascii=False)+"\n", encoding="utf-8")
        for warning in report["layout_warnings"]:
            print(f"warning: {warning}", file=sys.stderr)
    except (ValueError, KeyError, TypeError, AttributeError, OSError) as error:
        parser.exit(1, f"diagram: {error}\n")


if __name__ == "__main__":
    main()
