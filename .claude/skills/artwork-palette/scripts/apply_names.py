#!/usr/bin/env python3
"""Apply hand-curated names/families to an extracted palette (palette.json + adjacency.json).

  python apply_names.py OUTDIR names.json
names.json: {"#caa6c8": {"name": "lilac", "family": "violet-magenta", "note": "..."}, ...}
Hex keys must match palette.json; unknown keys are reported, missing colours keep auto names.
"""
import json
import os
import sys

out, names_path = sys.argv[1], sys.argv[2]
names = {k.lower(): v for k, v in json.load(open(names_path)).items()}
pp, ap = os.path.join(out, "palette.json"), os.path.join(out, "adjacency.json")
pal, adj = json.load(open(pp)), json.load(open(ap))
seen = set()
for c in pal["colors"]:
    n = names.get(c["hex"].lower())
    if n:
        seen.add(c["hex"].lower())
        c.update({k: v for k, v in n.items() if k in ("name", "family", "note")})
by_id = {c["id"]: c["name"] for c in pal["colors"]}
for key in ("workhorse_pairs", "signature_pairs", "avoided_pairs", "go_together", "kept_apart"):
    for r in adj.get(key, []):
        r["names"] = [by_id[r["a"]], by_id[r["b"]]]
for t in adj.get("triads", []):
    t["names"] = [by_id[i] for i in t["ids"]]
json.dump(pal, open(pp, "w"), indent=1)
json.dump(adj, open(ap, "w"))
missing = set(names) - seen
print(f"named {len(seen)}/{len(pal['colors'])}" + (f"; unknown hex: {sorted(missing)}" if missing else ""))
