#!/usr/bin/env python3
"""Search the adjacent Skydex snapshot locally. Uses only Python's standard library."""
import argparse
import hashlib
import json
import math
from pathlib import Path


def key(text):
    return " ".join(text.casefold().split())


def distance(ra, dec, row):
    a, d, b, e = map(math.radians, (ra, dec, row["ra_deg"], row["dec_deg"]))
    h = math.sin((d - e) / 2)**2 + math.cos(d) * math.cos(e) * math.sin((a - b) / 2)**2
    return 7200 * math.degrees(math.asin(math.sqrt(min(1, h))))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--id", help="Exact name, identifier or related ID")
    group.add_argument("--cone", nargs=3, type=float, metavar=("RA_DEG", "DEC_DEG", "ARCSEC"))
    args = parser.parse_args()
    if args.cone:
        ra, dec, radius = args.cone
        if not (0 <= ra <= 360 and -90 <= dec <= 90 and 0 < radius <= 648000):
            parser.error("Check RA, Dec and cone radius.")
    head, body = Path(__file__).with_name("v1.jsonl").read_bytes().split(b"\n", 1)
    info = json.loads(head)
    if info["schema_version"] != 1 or hashlib.sha256(body).hexdigest() != info["body_sha256"]:
        parser.error("Unexpected schema or damaged snapshot. Download v1.jsonl again.")

    hits = []
    for raw in body.splitlines():
        row = json.loads(raw)
        if args.cone:
            if row["moving"] or row["ra_deg"] is None or row["dec_deg"] is None:
                continue
            sep = distance(ra, dec, row)
            if sep > radius:
                continue
            row["separation_arcsec"] = round(sep, 3)
        else:
            fields = {"name": [row["name"]], "identifiers": row["identifiers"],
                      "related_identifiers": row.get("related_identifiers", [])}
            matches = [k for k, ids in fields.items() if key(args.id) in map(key, ids)]
            if not matches:
                continue
            row["matched_fields"] = matches
        row["url"] = "https://skydex.org/" + row["slug"]
        hits.append(row)
    hits.sort(key=lambda r: (r["type"] != "member", r.get("separation_arcsec", 0)))
    print(json.dumps({"manifest": info, "matches": hits}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
