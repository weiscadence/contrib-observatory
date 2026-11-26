#!/usr/bin/env python3
"""Print a seeded random sample of declared detections for hand audit."""
import json, collections, random, os
HERE = os.path.dirname(os.path.abspath(__file__))
r = [json.loads(l) for l in open(os.path.join(HERE, "prs.jsonl"))]
print(collections.Counter(x["model_family"] for x in r).most_common())
print(collections.Counter(x["evidence_where"] for x in r))
random.seed(1)
d = [x for x in r if x["declared"]]
for x in random.sample(d, min(40, len(d))):
    print(x["repo"].split("/")[1], x["number"], x["evidence_where"], x["model_family"], "|", (x["evidence"] or "")[:110].replace("\n", " "))
