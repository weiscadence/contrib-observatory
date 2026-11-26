#!/usr/bin/env python3
"""Step 3: deterministic keyword classifier, finding text -> one taxonomy class.

Rules are tried in order; the first class whose pattern matches wins. The rubric tag is NOT an
input (it is used only as a second reference in metrics). Development: rules were tuned against
rubric tags on ai_rubric findings; gold/gold-40.jsonl was labelled before the classifier existed
and was not used for tuning.  Bump CLASSIFIER_VERSION on any rule change.
"""
import json, os, re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.environ.get("OBS_OUT", f"{ROOT}/out")
CLASSIFIER_VERSION = "kw-v1"
CLASSES = ["reuse", "api-design", "generality", "docs", "naming", "placement", "scope", "correctness",
           "root-cause", "tests", "ci", "policy", "attribution", "proof-quality", "non-actionable", "other"]
# rubric tag -> taxonomy class (reference only)
RUBRIC_MAP = {"documentation": "docs", "quality-pass": "docs"}

RULES = [
    ("policy", r"ai[_ ]policy|disallows using ai|autonomous agent|\bcla\b|licen[cs]e"),
    ("non-actionable", r"^(thanks|thank you|looks good|lgtm)|this landed|security notice|^\W*verdict: approve|"
                       r"we have opened #\d+|happy to merge|between we've checked everything"),
    ("correctness", r"\bfalse\b|counterexample|is incorrect|contradict|does not hold|not faithful|"
                    r"\bunsound\b|fails? (at|for) |not available as written|witness\."),
    ("root-cause", r"root cause|was just lost|add it back|at the source|already owns|instead of patching"),
    ("tests", r"\btest(s|_\w+)?\b|test_\w+"),
    ("ci", r"\bci\b|workflow|ci fails|build fails"),
    ("attribution", r"\bcit(e|ed|es|ation)\b|stacks tag|credit|attribut|hardy|`roadmap:"),
    ("scope", r"\brevert\b|separate pr|unrelated|premature|off-roadmap|in this pr\b|switch all other|"
              r"does not match the diff|out of scope|speculative|absent from main|before the roadmap|"
              r"(pr|description) (instead )?claims"),
    ("reuse", r"already (exists|proved|provided|provides|used|in mathlib)|duplicat|repeats|restates|reprov|re-prov|"
              r"existing (lemma|theorem|result|api)|\bwrapper\b|\balias\b|redundant|manually (proves|partitions)|"
              r"copies (the|most)|direct speciali[sz]ation of|is `[^`]+` with|delete (this|the) theorem"),
    ("docs", r"docstring|module (overview|heading|doc)|overclaim|misleading|\bdescription\b|"
             r"main-definition list|\bq\d\b|reads as|documentation|documented|quality pass|\bheading\b|overview"),
    ("placement", r"\bimport\b|\bmove (it|both|the|this|all)\b.*(file|module|`tauceti/|\.lean)|"
                  r"belongs (in|to) the existing|module whose|placement|placing"),
    ("proof-quality", r"\brw\b|`show|simp only|simp \[|brittle|fragile|rewrite chain|bare `rfl`|rintro|tactic|golf|"
                      r"`?body\b|more natural|\b\d+ lines\b"),
    ("naming", r"\brename|\bname\b|namespace|\bnamed\b|dot-notation|method on"),
    ("generality", r"generali|hypothes|unnecessar(y|ily)|exclud|specialis|specializ|only for|under-general|"
                   r"fixed to|works over any|forces callers|canonical|restrict|over any|weaken|\bassum"),
    ("api-design", r"\bprivate\b|\bpublic\b|@\[simp\]|\bapi\b|\bexpose|\bexport|\bcomment\b"),
]
COMPILED = [(c, re.compile(p, re.I | re.M)) for c, p in RULES]


def classify(text):
    t = re.sub(r"^\s*- `[^`]+`\s*[—-]\s*", "", text)  # drop the path prefix of rubric bullets
    for c, rx in COMPILED:
        if rx.search(t): return c
    return "other"


def main():
    F = [json.loads(l) for l in open(f"{OUT}/findings.jsonl")]
    with open(f"{OUT}/findings.classified.jsonl", "w") as fh:
        for f in F:
            f["class"] = classify(f["text"]); f["classifier"] = CLASSIFIER_VERSION
            f["rubric_class"] = RUBRIC_MAP.get(f["rubric"], f["rubric"]) if f["rubric"] else None
            fh.write(json.dumps(f, sort_keys=True, ensure_ascii=False) + "\n")
    print(f"[{CLASSIFIER_VERSION}] classified {len(F)} findings")


if __name__ == "__main__":
    main()
