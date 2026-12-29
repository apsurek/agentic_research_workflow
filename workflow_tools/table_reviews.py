"""Group numerical checks in traced TeX tables, retaining exact source spans."""
from collections import Counter, defaultdict
from difflib import SequenceMatcher
import re

from research_review import digest
from tex_dependencies import COMMAND, INCLUDES

ENV = re.compile(r"\\(begin|end)\s*\{((?:table|sidewaystable|longtable|tabular|tabularx|"
                 r"tabulary|xltabular|longtblr|tblr|wraptable)\*?)\}|\\label\s*\{([^{}]+)\}")


def aggregate(trace, raw, audit):
    children = defaultdict(list)
    for edge in trace["edges"]:
        if edge["command"] in INCLUDES:
            children[edge["source"]].append(edge)
    rows = defaultdict(list)
    for cid, row in audit["candidates"].items():
        rows[row["source"], row["line"]].append((row["column"]-1, cid))
    stack, spans, issues, labels, ids = [], [], [], [], []
    groups, seen, ordinals = {}, set(), Counter()

    def close():
        source, line, _ = spans[0][:3]
        ordinals[source] += 1
        key = labels[0] if labels else f"{source}#{ordinals[source]}"
        if key in groups:
            issues.append(f"Duplicate table identifier {key}")
            key = f"{key}@{source}:{line}:{len(groups)}"
        cells = list(dict.fromkeys(ids))
        counts = Counter(audit["candidates"][i]["status"] for i in cells)
        paths = set()
        for cid in cells:
            mapping = audit["mappings"].get(cid)
            if isinstance(mapping, dict) and isinstance(mapping.get("operands"), dict):
                paths.update(v["path"] for v in mapping["operands"].values()
                             if isinstance(v, dict) and isinstance(v.get("path"), str))
        evidence = {p:audit["evidence"].get(p) for p in sorted(paths)}
        source_hash = digest([[name, part] for name, _, _, part in spans])
        identity = dict(target=audit["target"], table=key, source_sha256=source_hash,
                        evidence=evidence, checks=[[i, {k:v for k,v in audit["candidates"][i].items() if k != "line"},
                        audit["mappings"].get(i)] for i in cells])
        groups[key] = dict(source=source, line=line, labels=list(labels),
            sources=sorted({s[0] for s in spans}), source_sha256=source_hash, evidence=evidence,
            review_sha256=digest(identity), cells=cells, counts=dict(counts),
            methods=dict(Counter(audit["candidates"][i]["method"] for i in cells
                                 if audit["candidates"][i]["status"] == "matched")),
            complete=set(counts) <= {"matched","nonclaim"})
        spans.clear()
        labels.clear()
        ids.clear()

    def walk(name, parents):
        if name in parents or name not in raw:
            issues.append(f"Cannot expand {name}")
            return
        seen.add(name)
        edges = iter(children[name])
        for line, original in enumerate(raw[name].decode().splitlines(keepends=True), 1):
            text, stop, _ = re.split(r"(?<!\\)%", original, 1)[0].partition(r"\end{document}")
            events = [(m.start(), "env", m) for m in ENV.finditer(text)]
            events += [(m.start(), "include", m) for m in COMMAND.finditer(text) if m[1] in INCLUDES]
            events += [(col, "cell", cid) for col, cid in rows[name, line]]
            cursor = 0
            for pos, kind, item in sorted(events, key=lambda e:e[0]):
                if kind == "cell":
                    if stack:
                        ids.append(item)
                    continue
                if stack and pos > cursor:
                    spans.append((name, line, cursor, original[cursor:pos]))
                cursor = pos
                if kind == "include":
                    edge = next(edges, {})
                    if edge.get("line") == line and edge.get("command") == item[1] and edge.get("target"):
                        walk(edge["target"], parents | {name})
                    elif stack:
                        issues.append(f"Unresolved table input at {name}:{line}")
                elif item[3]:
                    if stack:
                        labels.append(item[3])
                elif item[1] == "begin":
                    stack.append(item[2])
                elif not stack or stack[-1] != item[2]:
                    issues.append(f"Unbalanced {item[2]} at {name}:{line}")
                else:
                    spans.append((name, line, cursor, original[cursor:item.end()]))
                    cursor = item.end()
                    stack.pop()
                    if not stack:
                        close()
            if stack:
                spans.append((name, line, cursor, original[cursor:]))
            if stop:
                break

    for name in [trace["entry"], *sorted(raw)]:
        if name not in seen:
            walk(name, set())
            if stack:
                issues.append(f"Unclosed table in {name}")
                stack.clear()
                spans.clear()
                ids.clear()
                labels.clear()
    members = set()
    for key, table in groups.items():
        for cid in table["cells"]:
            members.add(cid)
            audit["candidates"][cid].setdefault("tables", {})[key] = table["review_sha256"]
    if issues:
        for table in groups.values():
            table["complete"] = False
    audit.update(tables=groups, table_issues=issues)
    return dict(tables=len(groups), table_candidates=len(members),
                outside_tables=len(audit["candidates"])-len(members), issues=issues,
                units={k:{field:v for field,v in t.items() if field != "cells"}
                       for k,t in groups.items()})


def changes(before, after):
    """Show displayed value changes and distinguish evidence-only drift."""
    result = {}
    for key in sorted(before["tables"].keys() | after["tables"].keys()):
        old, new = before["tables"].get(key), after["tables"].get(key)
        if not old or not new:
            result[key] = dict(status="added" if new else "removed")
            continue
        if old["review_sha256"] == new["review_sha256"]:
            continue
        def cells(audit, table):
            return [{k:audit["candidates"][i][k] for k in
                     ("source","line","column","relation","number","percent","status")}
                    for i in table["cells"]]
        left, right = cells(before, old), cells(after, new)
        def values(items):
            return [(r["relation"],r["number"],r["percent"]) for r in items]
        edits = [dict(previous=left[a:b], current=right[c:d])
                 for tag,a,b,c,d in SequenceMatcher(None, values(left), values(right),
                                                    autojunk=False).get_opcodes() if tag != "equal"]
        result[key] = dict(status="recheck", edits=edits, previous=old["review_sha256"],
                           current=new["review_sha256"], evidence_changed=old["evidence"] != new["evidence"])
    return result
