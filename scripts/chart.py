#!/usr/bin/env python3
"""Plot Source-Data Biological Charts as Editable Vector SVG with Row-Level Provenance.

Keeps all labels as editable SVG text (svg.fonttype = 'none'), uses colorblind-safe
Okabe-Ito colors + distinct markers, tags every plotted bar/point with its source CSV
line ID (svg_id = 'row-<line>'), and rewrites Matplotlib shorthand CSS fonts into
longhand font properties for maximum cross-renderer compatibility.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
from pathlib import Path
import re
import sys
import tempfile
import xml.etree.ElementTree as ET

# Okabe-Ito colorblind-safe publication palette
COLORS = ("#0072B2", "#D55E00", "#009E73", "#CC79A7", "#E69F00", "#56B4E9", "#334155")
MARKERS = ("o", "s", "^", "D", "v", "P", "X")
SVG = "http://www.w3.org/2000/svg"
ET.register_namespace("", SVG)
ET.register_namespace("xlink", "http://www.w3.org/1999/xlink")


def finite(value) -> float:
    parsed = float(value)
    if not math.isfinite(parsed):
        raise ValueError(f"Non-finite numeric value {value!r}")
    return parsed


def load_rows(path: Path, args) -> tuple[list[dict], list[int]]:
    rows = []
    seen = set()
    omitted = []
    delim = "\t" if (args.tsv or path.suffix.lower() == ".tsv") else ","
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream, delimiter=delim)
        names = reader.fieldnames or []
        fields = {args.x, args.y, args.series, args.lower, args.upper} - {None}
        if len(names) != len(set(names)):
            raise ValueError("Duplicate column header in source table")
        if fields - set(names):
            raise ValueError(f"Missing required table columns: {sorted(fields - set(names))}")
        for row in reader:
            index = reader.line_num
            if None in row:
                raise ValueError(f"Extra unnamed values in source row ending at line {index}")
            if not all(row[k] is not None and row[k].strip() for k in fields):
                if args.skip_missing:
                    omitted.append(index)
                    continue
                raise ValueError(f"Blank source field in row ending at line {index} (pass --skip-missing to omit & record)")
            x = row[args.x].strip()
            x = x if args.x_type == "category" else finite(x)
            y = finite(row[args.y])
            series = row[args.series].strip() if args.series else None
            key = (series, x)
            if key in seen and args.kind != "scatter":
                raise ValueError(f"Duplicate (series, x)={key!r} at line {index}; aggregate transparently or use scatter")
            seen.add(key)
            record = {"line": index, "series": series, "x": x, "y": y}
            if args.lower:
                lo, hi = finite(row[args.lower]), finite(row[args.upper])
                if lo > y or hi < y:
                    raise ValueError(f"Interval [{lo}, {hi}] does not bracket y={y} at line {index}")
                record.update({"lower": lo, "upper": hi})
            rows.append(record)
    if not rows:
        raise ValueError("Source table produced zero plottable rows")
    return rows, omitted


def draw(rows: list[dict], args, plt):
    fig, ax = plt.subplots(figsize=tuple(args.inches), layout="constrained")
    categories = list(dict.fromkeys(r["x"] for r in rows))
    groups = list(dict.fromkeys(r["series"] for r in rows))
    if len(groups) > len(COLORS):
        raise ValueError(f"{len(groups)} series exceed {len(COLORS)}-color distinguishable palette; split into panels")

    point_ids = {}
    for index, group in enumerate(groups):
        recs = [r for r in rows if r["series"] == group]
        if args.kind == "line":
            recs.sort(key=lambda r: (categories.index(r["x"]) if args.x_type == "category" else r["x"]))
        x = [categories.index(r["x"]) if args.x_type == "category" else r["x"] for r in recs]
        y = [r["y"] for r in recs]
        err = [[r["y"] - r["lower"] for r in recs], [r["upper"] - r["y"] for r in recs]] if args.lower else None
        color = COLORS[index]
        if args.kind == "bar":
            slots = len(groups)
            width = 0.78 / slots
            pos = [v + width * (index - (slots - 1) / 2.0) for v in x]
            bars = ax.bar(
                pos, y, width * 0.9, yerr=err, capsize=4, color=color,
                edgecolor="#182b3a", linewidth=0.8, label=group,
                error_kw={"ecolor": "#182b3a", "elinewidth": 1.1},
            )
            for bar, row in zip(bars, recs):
                row["svg_id"] = f"row-{row['line']}"
                bar.set_gid(row["svg_id"])
        else:
            line, *_ = ax.errorbar(
                x, y, yerr=err, color=color, marker=MARKERS[index],
                linestyle="-" if args.kind == "line" else "none",
                capsize=4, label=group, linewidth=1.8, markersize=5.5,
            )
            line.set_gid(f"series-{index + 1}")
            for row in recs:
                row["svg_id"] = f"row-{row['line']}"
            point_ids[line.get_gid()] = [row["svg_id"] for row in recs]

    if args.x_type == "category":
        ax.set_xticks(range(len(categories)), categories, rotation=args.rotation,
                      ha="right" if args.rotation else "center")
    if args.log_y:
        ax.set_yscale("log")
    if args.hline is not None:
        ax.axhline(args.hline, color="#64748b", linestyle="--", linewidth=1.0, zorder=1)
    ax.set(xlabel=args.xlabel, ylabel=args.ylabel)
    title_text = f"{args.panel_label}   {args.title}" if args.panel_label else args.title
    ax.set_title(title_text, loc="left", pad=12, fontweight="bold", fontsize=12)
    ax.grid(axis="y", color="#e2e8f0", linewidth=0.7)
    ax.set_axisbelow(True)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    if args.kind == "bar" and not args.log_y:
        lo, hi = ax.get_ylim()
        ax.set_ylim(min(0, lo), max(0, hi) * 1.08)
    if args.series:
        ax.legend(frameon=False, loc="best")

    styles = [
        {
            "series": g,
            "color": COLORS[i],
            "marker": None if args.kind == "bar" else MARKERS[i],
            "series_svg_id": None if args.kind == "bar" else f"series-{i + 1}",
        }
        for i, g in enumerate(groups)
    ]
    return fig, styles, point_ids


def attach_point_ids(path: Path, point_ids: dict[str, list[str]]) -> None:
    if not point_ids:
        return
    tree = ET.parse(path)
    groups = {el.get("id"): el for el in tree.iter(f"{{{SVG}}}g")}
    for series_id, ids in point_ids.items():
        grp = groups.get(series_id)
        marks = [] if grp is None else list(grp.iter(f"{{{SVG}}}use"))
        if len(marks) != len(ids):
            raise ValueError(f"{series_id}: expected {len(ids)} editable markers, found {len(marks)}")
        for mark, mid in zip(marks, ids):
            mark.set("id", mid)
    tree.write(path, encoding="utf-8", xml_declaration=True)


def svg_longhand_fonts(path: Path) -> None:
    shorthand = re.compile(r"\bfont:\s*(?:(700|bold)\s+)?([\d.]+px)\s+'DejaVu Sans'")
    def longhand(m):
        weight, size = m.groups()
        return f"font-family: DejaVu Sans, Liberation Sans, Arial, sans-serif; font-size: {size}; font-weight: {weight or 400}"
    path.write_text(shorthand.sub(longhand, path.read_text(encoding="utf-8")), encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("svg", type=Path)
    parser.add_argument("--report", type=Path, required=True)
    parser.add_argument("--kind", choices=["bar", "line", "scatter"], required=True)
    parser.add_argument("--x", required=True)
    parser.add_argument("--y", required=True)
    parser.add_argument("--x-type", choices=["number", "category"], required=True)
    parser.add_argument("--series", default=None)
    parser.add_argument("--lower", default=None, help="Column with lower interval endpoint (exact, not invented).")
    parser.add_argument("--upper", default=None, help="Column with upper interval endpoint (exact, not invented).")
    parser.add_argument("--title", required=True)
    parser.add_argument("--xlabel", required=True)
    parser.add_argument("--ylabel", required=True)
    parser.add_argument("--panel-label", default=None, help="Optional panel letter prefix, e.g. B.")
    parser.add_argument("--rotation", type=int, default=0)
    parser.add_argument("--inches", type=float, nargs=2, default=(6.8, 4.4))
    parser.add_argument("--log-y", action="store_true")
    parser.add_argument("--hline", type=float, default=None, help="Optional reference horizontal dashed line.")
    parser.add_argument("--tsv", action="store_true")
    parser.add_argument("--skip-missing", action="store_true")
    args = parser.parse_args()

    if bool(args.lower) != bool(args.upper):
        parser.error("Supply both --lower and --upper for interval error bars")
    if args.kind == "bar" and args.x_type != "category":
        parser.error("Bar charts require --x-type category")
    if len({p.resolve() for p in (args.source, args.svg, args.report)}) != 3:
        parser.error("Keep source, svg, and report paths distinct")
    if not all(math.isfinite(v) and v > 0 for v in args.inches):
        parser.error("Figure inches must be positive finite numbers")

    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        matplotlib.rcParams.update({
            "svg.fonttype": "none",
            "pdf.fonttype": 42,
            "svg.hashsalt": "bio-pathway-chart",
            "font.family": "DejaVu Sans",
            "axes.labelcolor": "#182b3a",
            "xtick.color": "#182b3a",
            "ytick.color": "#182b3a",
        })
        rows, missing = load_rows(args.source, args)
        fig, styles, point_ids = draw(rows, args, plt)
        args.svg.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=args.svg.parent) as staging:
            cand = Path(staging) / "chart.svg"
            fig.savefig(cand, format="svg", metadata={"Date": None})
            plt.close(fig)
            attach_point_ids(cand, point_ids)
            svg_longhand_fonts(cand)
            cand.replace(args.svg)
        report = {
            "source": str(args.source),
            "sha256": hashlib.sha256(args.source.read_bytes()).hexdigest(),
            "plot_kind": args.kind,
            "x_type": args.x_type,
            "columns": {k: getattr(args, k) for k in ("x", "y", "series", "lower", "upper")},
            "axis_labels": {"x": args.xlabel, "y": args.ylabel},
            "log_y": args.log_y,
            "rows": rows,
            "series_styles": styles,
            "omitted_missing_lines": missing,
            "matplotlib_version": matplotlib.__version__,
        }
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print(json.dumps({"svg": str(args.svg), "rows_plotted": len(rows), "series": len(styles)}, indent=2))
        return 0
    except (ImportError, OSError, ValueError) as err:
        sys.stderr.write(f"chart: {err}\n")
        return 1


if __name__ == "__main__":
    sys.exit(main())
