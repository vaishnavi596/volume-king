#!/usr/bin/env python3
"""B470: build a map of the BOT KING code (every module, function, class, what it says it does, what it calls, who calls it).
Output: CODE_MAP.json (for programs) + CODE_MAP.md (for reading / for the 4G AI). Pure stdlib; reads source only; never runs it."""
import ast
import json
import os
import sys

DIRS = ["backend", "src", "ops"]
SKIP = ("__pycache__",)


def first_line(doc):
    if not doc:
        return ""
    return " ".join(doc.strip().splitlines()[0].split())[:160]


def calls_of(node):
    names = set()
    for n in ast.walk(node):
        if isinstance(n, ast.Call):
            f = n.func
            if isinstance(f, ast.Name):
                names.add(f.id)
            elif isinstance(f, ast.Attribute):
                names.add(f.attr)
    return names


def scan(root):
    mods = {}
    for d in DIRS:
        base = os.path.join(root, d)
        if not os.path.isdir(base):
            continue
        for fn in sorted(os.listdir(base)):
            if not fn.endswith(".py") or any(s in fn for s in SKIP):
                continue
            path = d + "/" + fn
            try:
                src = open(os.path.join(base, fn), encoding="utf-8").read()
                tree = ast.parse(src)
            except (OSError, SyntaxError, ValueError):
                continue
            funcs = []
            for node in ast.walk(tree):
                if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                    funcs.append({"name": node.name, "line": node.lineno, "end": getattr(node, "end_lineno", node.lineno),
                                  "kind": "class" if isinstance(node, ast.ClassDef) else "def",
                                  "doc": first_line(ast.get_docstring(node)), "calls": sorted(calls_of(node))})
            imports = sorted({(a.name if isinstance(n, ast.Import) else (n.module or "")).split(".")[0]
                              for n in ast.walk(tree) if isinstance(n, (ast.Import, ast.ImportFrom)) for a in (n.names[:1] if isinstance(n, ast.Import) else [None]) if (a is not None or n.module)})
            mods[path] = {"lines": src.count("\n") + 1, "doc": first_line(ast.get_docstring(tree)), "imports": imports, "funcs": funcs}
    return mods


def callers(mods):
    index = {}
    for path, m in mods.items():
        for f in m["funcs"]:
            index.setdefault(f["name"], []).append(path)
    used = {}
    for path, m in mods.items():
        for f in m["funcs"]:
            for c in f["calls"]:
                if c in index and not (len(index[c]) == 1 and index[c][0] == path and c == f["name"]):
                    used.setdefault(c, set()).add(path.split("/")[-1] + ":" + f["name"])
    return used


def markdown(mods):
    used = callers(mods)
    out = ["# BOT KING code map (auto-generated; one line per function: name:line - what it says - who calls it)", ""]
    for path, m in mods.items():
        out.append("## %s (%d lines) %s" % (path, m["lines"], m["doc"]))
        local = {x for x in m["imports"] if any(x + ".py" in p for p in mods)}
        if local:
            out.append("uses: " + ", ".join(sorted(local)))
        for f in sorted(m["funcs"], key=lambda f: f["line"]):
            if f["name"].startswith("__") and not f["doc"]:
                continue
            who = sorted(used.get(f["name"], []))[:4]
            out.append("- %s %s:%d%s%s" % ("class" if f["kind"] == "class" else "def", f["name"], f["line"],
                                           (" - " + f["doc"]) if f["doc"] else "", (" <- " + ", ".join(who)) if who else ""))
        out.append("")
    return "\n".join(out)


def main():
    root = sys.argv[1] if len(sys.argv) > 1 else "."
    outdir = sys.argv[2] if len(sys.argv) > 2 else "."
    mods = scan(root)
    os.makedirs(outdir, exist_ok=True)
    with open(os.path.join(outdir, "CODE_MAP.json"), "w", encoding="utf-8") as fh:
        json.dump({"modules": mods}, fh, ensure_ascii=False, separators=(",", ":"))
    md = markdown(mods)
    with open(os.path.join(outdir, "CODE_MAP.md"), "w", encoding="utf-8") as fh:
        fh.write(md)
    print("modules", len(mods), "functions", sum(len(m["funcs"]) for m in mods.values()), "md bytes", len(md.encode("utf-8")))


if __name__ == "__main__":
    main()
