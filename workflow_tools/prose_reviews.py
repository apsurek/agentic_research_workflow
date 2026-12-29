"""Group outside-table numerical evidence by source statement."""
from collections import Counter, defaultdict
import hashlib
import re

from operations import require
from research_review import digest

BOUNDARY = re.compile(
    r"\n[ \t\r]*\n|\\(?:begin|end)\s*\{[^{}]*\}|\\(?:item|par|input|include|"
    r"footnote|caption|(?:sub)*section|chapter|maketitle)\b|[.!?](?=[}\])\"'”]*\s|$|\\footnote)")
ABBREV = re.compile(r"(?:\b(?:e\.g|i\.e|cf|vs|figs?|eqs?|no|dr|mr|mrs|prof|al|approx|pp?)|\b[A-Z])\.$")
REF = re.compile(r"\\(?:ref|autoref|[cC]ref|eqref)\*?\{([^{}]+)\}")


def boundaries(text):
    # Mask comments without moving source coordinates.
    visible = re.sub(r"(?<!\\)%[^\n]*", lambda m:" " * len(m[0]), text)
    for match in BOUNDARY.finditer(visible):
        if match[0] == "." and ABBREV.search(visible[max(0,match.start()-12):match.end()]):
            continue
        if match[0] in ".!?":
            yield match.end()
        else:
            yield match.start()
            if match[0].startswith((r"\begin", r"\end")):
                yield match.end()
    yield len(text)


def aggregate(content, audit, overrides):
    require(isinstance(overrides, dict), "Expected prose overrides keyed by claim ID")
    groups, issues, by_source = {}, [], defaultdict(list)
    for key, spec in overrides.items():
        require(isinstance(spec, dict) and re.fullmatch(r"[A-Za-z][\w-]*", key)
                and isinstance(spec.get("source"), str) and isinstance(spec.get("wording"), str),
                "Invalid prose override")
    for cid, row in audit["candidates"].items():
        if not row.get("tables"):
            by_source[row["source"]].append(cid)
    labels = {label:t["review_sha256"] for t in audit["tables"].values() for label in t["labels"]}
    used, occurrences = set(), Counter()
    for name, ids in by_source.items():
        text = content[name].decode()
        starts = [0] + [m.end() for m in re.finditer(r"\r\n?|\n", text)]
        points = {}
        for cid in ids:
            row = audit["candidates"][cid]
            points[cid] = starts[row["line"]-1] + row["column"]-1
        manual = {}
        cuts = {0, *boundaries(text)}
        for key, spec in overrides.items():
            if spec["source"] != name:
                continue
            quote = spec["wording"]
            if not quote.strip() or text.count(quote) != 1:
                issues.append(f"{key}: expected one exact quote")
                continue
            start = text.index(quote)
            end = start + len(quote)
            if any(start < b and a < end for a,b in manual):
                issues.append(f"{key}: overlapping quotes")
                continue
            manual[start,end] = key
            cuts = {n for n in cuts if not start < n < end} | {start, end}
        cuts = sorted(cuts)
        cursor = 0
        for start, end in zip(cuts, cuts[1:]):
            selected = []
            while cursor < len(ids) and points[ids[cursor]] < end:
                selected.append(ids[cursor])
                cursor += 1
            if not selected:
                continue
            quote = text[start:end].strip()
            key = manual.get((start,end))
            if key:
                used.add(key)
            else:
                template = re.sub(r"\d+(?:[.,]\d+)*", "#", quote)
                anchor = digest([name, template])
                occurrences[anchor] += 1
                key = f"auto:{anchor}:{occurrences[anchor]}"
            refs = {label.strip() for group in REF.findall(quote) for label in group.split(",")}
            related = {k:labels[k] for k in refs if k in labels}
            checks, paths, counts = [], set(), Counter()
            for cid in selected:
                row = audit["candidates"][cid]
                counts[row["status"]] += 1
                rule = audit["mappings"].get(cid)
                if isinstance(rule, dict) and isinstance(rule.get("operands"), dict):
                    paths.update(v["path"] for v in rule["operands"].values()
                                 if isinstance(v, dict) and isinstance(v.get("path"), str))
                checks.append([row["number"], row["relation"], row["percent"], row["status"], rule])
            evidence = {p:audit["evidence"].get(p) for p in sorted(paths)}
            token = digest([audit["target"], name, key, quote, checks, related, evidence])
            for cid in selected:
                audit["candidates"][cid]["prose"] = {key:token}
            groups[key] = dict(source=name, line=audit["candidates"][selected[0]]["line"],
                wording=quote, wording_sha256=hashlib.sha256(quote.encode()).hexdigest(),
                review_sha256=token, candidates=selected, counts=dict(counts), evidence=evidence,
                related_tables=related, complete=set(counts) <= {"matched","nonclaim"},
                nonclaim=all(c[3] == "nonclaim" for c in checks))
        require(cursor == len(ids), "Unassigned prose candidate")
    issues.extend(f"{k}: no mapped source numbers" for k in sorted(overrides.keys()-used))
    audit.update(prose=groups, prose_issues=issues)
    return dict(issues=issues, units={k:{field:v for field,v in row.items()
                 if field != "candidates"} for k,row in groups.items() if not row["nonclaim"]},
                nonclaim_groups=sum(row["nonclaim"] for row in groups.values()))


def changes(before, after):
    result = {}
    for key in sorted(before["prose"].keys() | after["prose"].keys()):
        old, new = before["prose"].get(key), after["prose"].get(key)
        if old and new and old["review_sha256"] == new["review_sha256"]:
            continue
        result[key] = dict(status="added" if not old else "removed" if not new else "recheck",
                           previous=old, current=new)
    return result
