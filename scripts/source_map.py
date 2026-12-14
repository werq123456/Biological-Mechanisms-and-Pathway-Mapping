"""Optional direct lookup of values and assertions in original tables."""
import csv
import hashlib
import math
from pathlib import Path


def digest(p):
    with p.open("rb") as fp:
        h = hashlib.sha256()
        for block in iter(lambda: fp.read(1048576), b""):
            h.update(block)
        return h.hexdigest()


def resolve(spec, origin, outputs):
    sources = {r["id"]: r for r in spec["sources"]}
    if len(sources) != len(spec["sources"]):
        raise ValueError("Repeated source ID")
    files, tables, hashes, warnings, cells = {}, {}, {}, [], []
    for key, row in sources.items():
        path = (origin.parent / row["file"]).resolve()
        if path in outputs:
            raise ValueError("Output would overwrite an input")
        if not path.is_file():
            if row.get("sha256"):
                raise ValueError(f"{key}: pinned source is missing")
            warnings.append(f"{key}: file unavailable locally. Check locator before release.")
            continue
        if path not in hashes:
            hashes[path] = digest(path)
        if row.get("sha256", hashes[path]) != hashes[path]:
            raise ValueError(f"{key}: source hash mismatch")
        row["sha256"] = hashes[path]
        files[key] = path
    allowed = {
        "nodes": {"color_value", "size_value", "label", "sublabel", "kind", "compartment"},
        "edges": {"from", "to", "relation", "value", "label"},
        "components": {"label", "detail", "kind"},
        "connections": {"from", "to", "kind", "direction", "condition", "label"},
    }
    for bucket in allowed:
        for obj in spec.get(bucket, []):
            for field, bind in obj.get("bind", {}).items():
                if field not in allowed[bucket]:
                    raise ValueError(f"Unsupported binding {field}")
                sid, key, match, column = (bind[k] for k in ("source", "key", "match", "column"))
                if sid not in files:
                    raise ValueError(f"{sid}: missing table")
                path = files[sid]
                if (path, key) not in tables:
                    lookup = {}
                    with path.open(encoding="utf-8-sig", newline="") as stream:
                        reader = csv.DictReader(stream, delimiter="\t" if path.suffix.lower()==".tsv" else ",")
                        headers = reader.fieldnames or []
                        if key not in headers or len(headers) != len(set(headers)):
                            raise ValueError(f"{sid}: check headers and key column {key}")
                        for record in reader:
                            label = (record[key] or "").strip()
                            if not label or label in lookup or None in record:
                                raise ValueError(f"{sid} line {reader.line_num}: ambiguous key or malformed row")
                            lookup[label] = (reader.line_num, record)
                    tables[path, key] = lookup
                item = tables[path, key].get(str(match))
                if item is None:
                    raise ValueError(f"{sid}: missing {key}={match}")
                line, record = item
                raw = (record.get(column) or "").strip()
                if not raw:
                    raise ValueError(f"{sid} line {line}: missing {column}")
                if field in {"value", "size_value", "color_value"}:
                    actual = float(raw)
                    if not math.isfinite(actual):
                        raise ValueError(f"{sid} line {line}: non-finite value")
                else:
                    actual = raw
                if field in obj:
                    prior = obj[field]
                    if isinstance(prior, list):
                        prior = "/".join(prior)
                    if prior != actual:
                        raise ValueError(f"{obj['id']}.{field} contradicts {sid} line {line} column {column}")
                elif field in {"from","to","kind","direction","compartment","relation"}:
                    raise ValueError(f"Declare {field} in the drawing to check against the source")
                else:
                    obj[field] = actual
                if sid not in obj.setdefault("evidence", []):
                    obj["evidence"].append(sid)
                obj.setdefault("_cell", {})[field] = f"{sid}:{line}:{column}"
                cells.append(dict(group=bucket, id=obj["id"], field=field, source=sid,
                                  line=line, column=column, raw=raw))
    for path, _ in tables:
        if digest(path) != hashes[path]:
            raise ValueError("Source table changed during lookup")
    return {"spec_sha256": digest(origin), "cells": cells, "warnings": warnings}
