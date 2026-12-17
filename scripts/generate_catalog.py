#!/usr/bin/env python3
"""Export Skydex findings and explicitly linked catalog rows as one offline JSONL snapshot."""
from __future__ import annotations

import csv
import hashlib
import json
import math
import subprocess
from collections import Counter
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
INPUTS = [":(glob)findings/*.md", ":(glob)findings/code/*/catalog.csv"]
LOADER = getattr(yaml, "CSafeLoader", yaml.SafeLoader)
RELATED = {
    "tic": "TIC", "tic_id": "TIC",
    "gaia_dr3": "Gaia DR3", "gaia_dr3_id": "Gaia DR3", "gaia_dr3_source_id": "Gaia DR3",
    "gaia_dr4": "Gaia DR4", "gaia_dr4_id": "Gaia DR4", "gaia_dr4_source_id": "Gaia DR4",
}


def identifiers(value):
    """Preserve catalog namespaces and large IDs without generating bare numeric aliases."""
    if isinstance(value, list):
        return [s for item in value for s in identifiers(item)]
    if isinstance(value, dict):
        return [f"{key} {s}" for key, item in value.items() for s in identifiers(item)]
    return [str(value).strip()] if value is not None and str(value).strip() else []


def position(row):
    ra, dec, epoch = (row.get(k) for k in ("ra_deg", "dec_deg", "epoch_mjd"))
    if ra in (None, "") and dec in (None, ""):
        ra = dec = None
    else:
        ra, dec = float(ra), float(dec)
        if not (0 <= ra <= 360 and -90 <= dec <= 90):
            raise ValueError("invalid ICRS position")
    epoch = float(epoch) if epoch not in (None, "") else None
    if epoch is not None and not math.isfinite(epoch):
        raise ValueError("invalid epoch")
    return {"ra_deg": ra, "dec_deg": dec, "epoch_mjd": epoch}


def file_reference(item):
    if isinstance(item, dict):
        return item.get("path") or item.get("file") or item.get("url")
    return item


def members(root, meta, common):
    # Never glob arbitrary tables, follow a supplied path, or execute a reproduction command.
    rel = f"findings/code/{common['slug']}/catalog.csv"
    repro = meta.get("reproduce")
    files = repro.get("files") if isinstance(repro, dict) else None
    if not isinstance(files, list) or rel not in map(file_reference, files):
        return "no_catalog", []
    path = root / rel
    try:
        if path.resolve() != path:
            raise ValueError("symlink in catalog path")
        with path.open(encoding="utf-8-sig", newline="") as stream:
            table = csv.DictReader(stream, strict=True)
            fields = table.fieldnames or []
            if not fields or len(set(fields)) != len(fields):
                raise ValueError("missing or duplicate headers")
            key = "object_name"
            if key not in fields:
                legacy = {"label", "name", "designation"}.intersection(fields)
                if len(legacy) != 1 or not {"ra_deg", "dec_deg"}.issubset(fields):
                    return "unsupported_schema", []
                key = legacy.pop()
            rows = []
            for n, row in enumerate(table, 1):
                if None in row or None in row.values() or not row[key].strip():
                    raise ValueError("ragged or unnamed row")
                related = [
                    f"{prefix} {row[k].strip()}" for k, prefix in RELATED.items()
                    if row.get(k, "").strip().isdigit()
                ]
                rows.append({
                    "type": "member", **common, "row": n, "name": row[key].strip(),
                    "identifiers": identifiers(row.get("identifiers", "").split(";")),
                    "related_identifiers": related, **position(row),
                })
            if len(rows) != meta["batch_count"]:
                return "count_mismatch", []
            return "indexed", rows
    except (OSError, csv.Error, TypeError, ValueError, OverflowError):
        return "invalid_catalog", []


def line(record):
    return (json.dumps(record, ensure_ascii=False, allow_nan=False, separators=(",", ":")) + "\n").encode()


def snapshot(root, revision):
    body = bytearray()
    coverage = Counter()
    findings = targets = 0
    for path in sorted((root / "findings").glob("[!_]*.md")):
        if path.resolve() != path:
            raise ValueError(f"symlink in {path}")
        # Same frontmatter delimiters as scripts/check_finding.py, including legacy entries.
        start, header, _ = path.read_text(encoding="utf-8").split("---", 2)
        meta = yaml.load(header, Loader=LOADER)
        if start or not isinstance(meta, dict) or not meta.get("id"):
            raise ValueError(f"invalid finding {path}")
        common = {
            "slug": path.stem, "moving": meta.get("moving") is True,
            "withdrawn": meta.get("withdrawn") is True or str(meta.get("status")).lower() == "withdrawn",
        }
        batch = meta.get("batch_count")
        state, rows = None, []
        if batch is not None:
            state, rows = members(root, meta, common)
            coverage[state] += 1
        try:
            coords = position(meta.get("coords") or {})
        except (AttributeError, TypeError, ValueError, OverflowError):
            coords = {**position({}), "invalid_position": True}
        body.extend(line({
            "type": "finding", **common, "name": meta.get("name") or path.stem,
            "kind": meta.get("kind"), "claim_type": meta.get("claim_type"),
            "status": meta.get("status"), "discoverer": meta.get("discoverer"),
            "identifiers": identifiers(meta.get("identifiers")),
            "batch_count": batch, "member_coverage": state, **coords,
        }))
        for row in rows:
            body.extend(line(row))
        findings += 1
        targets += len(rows)
    if not findings:
        raise ValueError("refusing to publish an empty catalog")
    return line({
        "type": "manifest", "schema_version": 1, "source_commit": revision,
        "repository": "macrogrants/skydex", "license": "CC-BY-4.0",
        "findings": findings, "members": targets, "batches": dict(sorted(coverage.items())),
        "body_sha256": hashlib.sha256(body).hexdigest(),
    }) + body


def main():
    def git(*args):
        return subprocess.check_output(["git", *args], cwd=ROOT, text=True).strip()

    if git("status", "--porcelain", "--", *INPUTS):
        raise SystemExit("Generate from a clean checkout of the findings.")
    # Ignore metadata-only bot commits so repeating the same export produces no diff.
    revision = git("log", "-1", "--format=%H", "--", *INPUTS)
    data = snapshot(ROOT, revision)
    dest = ROOT / "catalog" / "v1.jsonl"
    dest.parent.mkdir(exist_ok=True)
    tmp = dest.with_suffix(".tmp")
    tmp.write_bytes(data)
    tmp.replace(dest)
    print(data.split(b"\n", 1)[0].decode())


if __name__ == "__main__":
    main()
