"""Bounded, offline source-subflow compiler (plain CSV / pandas subset).

No notebook source is executed. Unknown statements invalidate bindings. The
supported expression grammar is intentionally small; unsupported computations
remain outside this route. Independent pandas results are compared with a
standard-library implementation before emitting a reviewed_program candidate.
Scientific and external-processing approval remain separate operator decisions.
"""
from __future__ import annotations

import argparse
import ast
import csv
import hashlib
import io
import json
import math
import posixpath
from pathlib import Path
from urllib.parse import unquote, urlsplit

ROOT = Path(__file__).resolve().parents[1]
METRICS = {"mean", "sum", "min", "max", "median", "std", "count"}
RIGHTS = {"AUTHOR_GENERATED_EXPERIMENT", "AUTHOR_GENERATED_TOOL_OUTPUT",
          "CONTENT_LICENSE_COVERS_DATA"}


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def literal(node):
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value
    return None


def column(node, receiver):
    if isinstance(node, ast.Subscript) and isinstance(node.value, ast.Name):
        if node.value.id == receiver:
            return literal(node.slice)
    # Attribute access is ambiguous with DataFrame methods: support brackets only.
    return None


def expression(node, receiver, depth=0):
    if depth > 8:
        raise ValueError("expression too deep")
    if (name := column(node, receiver)) is not None:
        return ("col", name)
    if isinstance(node, ast.Constant) and type(node.value) in (int, float):
        if math.isfinite(node.value) and abs(node.value) <= 1e15:
            return ("const", node.value)
    if isinstance(node, ast.BinOp):
        op = {ast.Add: "+", ast.Sub: "-", ast.Mult: "*", ast.Div: "/"}.get(type(node.op))
        if op:
            return (op, expression(node.left, receiver, depth+1),
                    expression(node.right, receiver, depth+1))
    raise ValueError("unsupported expression")


def reduction(node, frames):
    if not isinstance(node, ast.Call) or node.args or node.keywords:
        return None
    if not isinstance(node.func, ast.Attribute) or node.func.attr not in METRICS:
        return None
    selected = node.func.value
    if not isinstance(selected, ast.Subscript):
        return None
    value = literal(selected.slice)
    if value is None:
        return None
    base = selected.value
    groups = []
    if isinstance(base, ast.Call):
        f = base.func
        if not (isinstance(f, ast.Attribute) and f.attr == "groupby"
                and len(base.args) == 1 and not base.keywords):
            return None
        g = base.args[0]
        groups = [literal(x) for x in g.elts] if isinstance(g, ast.List) else [literal(g)]
        if not 1 <= len(groups) <= 3 or None in groups or len(set(groups)) != len(groups):
            return None
        base = f.value
    if not isinstance(base, ast.Name) or base.id not in frames or value in groups:
        return None
    path, load, assignments = frames[base.id]
    return {"path": path, "load": load, "assignments": list(assignments),
            "groups": groups, "value": value, "metric": node.func.attr}


def discover(raw):
    """Read a conservative linear notebook prefix; never execute notebook code."""
    book = json.loads(raw)
    if book.get("nbformat") != 4:
        raise ValueError("notebook format must be 4")
    aliases, paths, frames, found = set(), {}, {}, []
    for index, cell in enumerate(book["cells"]):
        if cell.get("cell_type") != "code":
            continue
        src = cell.get("source", "")
        src = "".join(src) if isinstance(src, list) else src
        try:
            tree = ast.parse(src)
        except (SyntaxError, ValueError):
            aliases.clear(); paths.clear(); frames.clear()
            continue
        for stmt in tree.body:
            # Recognize common scientific import declarations without importing
            # or executing them. Unknown code still invalidates all bindings.
            if isinstance(stmt, ast.Import) and all(
                x.name in {"pandas", "numpy", "matplotlib", "matplotlib.pyplot", "seaborn", "scipy", "math", "statistics"}
                for x in stmt.names
            ):
                for x in stmt.names:
                    name = x.asname or x.name.split(".")[0]
                    aliases.discard(name); frames.pop(name, None); paths.pop(name, None)
                    if x.name == "pandas": aliases.add(name)
                continue
            node = stmt.value if isinstance(stmt, (ast.Assign, ast.Expr)) else None
            candidate = reduction(node, frames)
            target = stmt.targets[0] if isinstance(stmt, ast.Assign) and len(stmt.targets)==1 else None
            if candidate is not None and (isinstance(stmt, ast.Expr) or isinstance(target, ast.Name)):
                candidate["cells"] = sorted({index, candidate.pop("load"),
                                             *(a[2] for a in candidate["assignments"])})
                candidate["anchor"] = index
                found.append(candidate)
                if isinstance(target, ast.Name):
                    frames.pop(target.id, None); paths.pop(target.id, None); aliases.discard(target.id)
                continue
            if isinstance(target, ast.Name):
                name = target.id
                if (val := literal(node)) is not None:
                    paths[name] = val; frames.pop(name, None); aliases.discard(name)
                    continue
                if (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
                    and isinstance(node.func.value, ast.Name) and node.func.value.id in aliases
                    and node.func.attr == "read_csv" and len(node.args)==1 and not node.keywords):
                    arg = node.args[0]
                    path = literal(arg) or (paths.get(arg.id) if isinstance(arg, ast.Name) else None)
                    if path and path.lower().endswith(".csv"):
                        frames[name] = (path, index, [])
                        paths.pop(name, None); aliases.discard(name)
                        continue
            if isinstance(target, ast.Subscript) and isinstance(target.value, ast.Name):
                name = target.value.id
                field = literal(target.slice)
                if name in frames and field is not None:
                    try:
                        expr = expression(node, name)
                        frames[name][2].append((field, expr, index))
                        continue
                    except ValueError:
                        pass
            # Unknown side effects, aliases, imports, loops or rebinding: fail closed.
            frames.clear(); aliases.clear(); paths.clear()
    return found


def required_columns(plan):
    needed = set(plan["groups"]) | {plan["value"]}
    # Backward slice through derived assignments. Keep ordered relevant operations.
    kept = []
    def columns(e):
        if e[0] == "col":
            return {e[1]}
        if e[0] == "const":
            return set()
        return columns(e[1]) | columns(e[2])
    for name, expr, cell in reversed(plan["assignments"]):
        if name in needed:
            needed.remove(name)
            needed.update(columns(expr))
            kept.append((name, expr, cell))
    return needed, list(reversed(kept))


# The following two functions are copied into generated references. They only
# interpret trusted, bounded IR; never evaluate source text or generated code.
def eval_ir(e, row):
    import operator
    if e[0] == "col":
        return float(row[e[1]])
    if e[0] == "const":
        return float(e[1])
    return {"+": operator.add, "-": operator.sub, "*": operator.mul,
            "/": operator.truediv}[e[0]](eval_ir(e[1], row), eval_ir(e[2], row))


def reference_rows(base, filename, groups, value, metric, assignments):
    import csv
    import math
    import statistics
    from collections import defaultdict
    buckets = defaultdict(list)
    with (base / filename).open(encoding="utf-8-sig", newline="") as stream:
        for row in csv.DictReader(stream):
            for name, expr, _ in assignments:
                row[name] = eval_ir(expr, row)
            key = tuple(str(row[g]) for g in groups)
            number = float(row[value])
            if not math.isfinite(number):
                raise ValueError("nonfinite input")
            buckets[key].append(number)
    funcs = {"mean": statistics.fmean, "sum": math.fsum, "min": min, "max": max,
             "median": statistics.median, "std": statistics.stdev, "count": len}
    return [(list(k), [float(funcs[metric](v))]) for k,v in sorted(buckets.items())]


def oracle_rows(raw, plan, required, assignments):
    """Independent pandas reproduction for the supported complete-data subset."""
    import pandas as pd
    import numpy as np
    import operator
    text = raw.decode("utf-8-sig")
    reader = csv.reader(io.StringIO(text))
    header = next(reader, [])
    if any(row and len(row)!=len(header) for row in reader):
        raise ValueError("ragged CSV")
    if len(set(header)) != len(header) or not required <= set(header):
        raise ValueError("missing or duplicate columns")
    frame = pd.read_csv(io.BytesIO(raw))
    if frame.empty or len(frame) > 100_000 or frame[list(required)].isna().any().any():
        raise ValueError("empty, oversized or missing input values")
    # Restrict grouping keys to original string columns, so sorting and JSON
    # representation match the source without coercing numeric/categorical keys.
    derived = {a[0] for a in assignments}
    for g in plan["groups"]:
        if g in derived or not frame[g].map(lambda x: isinstance(x, str)).all():
            raise ValueError("only original nonmissing string group keys supported")
    def eval_pd(e):
        if e[0] == "col":
            series = frame[e[1]]
            if not pd.api.types.is_numeric_dtype(series) or pd.api.types.is_bool_dtype(series):
                raise ValueError("non-numeric expression dependency")
            return series
        if e[0] == "const":
            return e[1]
        return {"+":operator.add,"-":operator.sub,"*":operator.mul,"/":operator.truediv}[e[0]](
            eval_pd(e[1]), eval_pd(e[2]))
    for name, expr, _ in assignments:
        frame[name] = eval_pd(expr)
    values = frame[plan["value"]]
    if not pd.api.types.is_numeric_dtype(values) or pd.api.types.is_bool_dtype(values):
        raise ValueError("non-numeric measure")
    if not np.isfinite(values.to_numpy(dtype=float)).all():
        raise ValueError("nonfinite measure")
    if plan["groups"]:
        series = getattr(frame.groupby(plan["groups"], sort=True)[plan["value"]], plan["metric"])()
        pairs = [(list(k) if isinstance(k, tuple) else [k], [float(v)]) for k,v in series.items()]
    else:
        pairs = [([], [float(getattr(values, plan["metric"])())])]
    if not pairs or not all(math.isfinite(v[0]) for _,v in pairs):
        raise ValueError("empty or undefined oracle")
    return pairs


def same_rows(left, right):
    return len(left)==len(right) and all(a==b and len(x)==len(y) and all(
        math.isfinite(u) and math.isfinite(v) and math.isclose(u,v,rel_tol=1e-10,abs_tol=1e-12)
        for u,v in zip(x,y,strict=True)) for (a,x),(b,y) in zip(left,right,strict=True))


def source_asset(state, source, plan, records):
    path = posixpath.normpath(posixpath.join(posixpath.dirname(source.get("resolved_path") or source["path"]), plan["path"]))
    if path.startswith(("../","/")) or ":" in path:
        raise ValueError("unsafe source path")
    matches = []
    for rec in records:
        if (rec.get("notebook_id") == source["id"] and rec.get("data_rights") in RIGHTS
            and (rec.get("repository_key") or "").lower() == source["repository_key"].lower()
            and rec.get("commit") == source["commit"]
            and (rec.get("source_path") or rec.get("path")) == path):
            item = {k:rec["asset"][k] for k in ("filename","url","sha256","bytes","license","license_url","attribution")}
            if unquote(urlsplit(item["url"]).path) != f'/{source["repository_key"]}/{source["commit"]}/{path}':
                continue
            matches.append(item)
    if not matches or any(x != matches[0] for x in matches):
        raise ValueError("no unique reviewed original asset")
    item = matches[0]
    from scripts.zenodo_factory_recipes import valid_input
    valid_input(item)
    raw = (state / "inputs" / item["sha256"]).read_bytes()
    if len(raw)!=item["bytes"] or sha(raw)!=item["sha256"]:
        raise ValueError("input checksum mismatch")
    return item, raw


def build(state, run, source, plan, records):
    import inspect
    import tempfile
    from scripts import zenodo_factory_recipes as factory
    item, raw = source_asset(state, source, plan, records)
    required, assignments = required_columns(plan)
    # Reconstruct one minimal joint projection from the original cached file;
    # do not reuse historical task-specific projections or export extra columns.
    if not required or len(required)>32:
        raise ValueError("unsupported dependency width")
    expected = oracle_rows(raw,plan,required,assignments)
    item["projection"] = {"mapping": {k:k for k in sorted(required)}}
    projected = factory.apply_projection(raw,item["projection"])
    with tempfile.TemporaryDirectory() as tmp:
        base = Path(tmp)
        (base/item["filename"]).write_bytes(projected)
        actual = reference_rows(base,item["filename"],plan["groups"],plan["value"],plan["metric"],assignments)
    if not same_rows(actual, expected):
        raise ValueError("source/reference disagreement")
    ir = {"asset":item["sha256"],"groups":plan["groups"],"value":plan["value"],"metric":plan["metric"],
          "assignments":[(a,b) for a,b,_ in assignments]}
    slug = "static_"+sha(json.dumps(ir,sort_keys=True).encode())[:16]
    output = slug+".json"
    title = f'{plan["metric"]} of {plan["value"]}' + (f' grouped by {plan["groups"]}' if plan["groups"] else "")
    def text_expr(e):
        if e[0]=="col": return repr(e[1])
        if e[0]=="const": return repr(e[1])
        return f'({text_expr(e[1])} {e[0]} {text_expr(e[2])})'
    instruction = (f'Read benchmark/datasets/{item["filename"]}. '+
        " ".join(f'Compute column {name!r} = {text_expr(e)} (quoted names denote columns).'
                 for name,e,_ in assignments)+
        f' Calculate {title}. Use sample standard deviation (ddof=1) if requested. '
        f'Write pred_results/{output} as a JSON array of objects with key (group values '
        'in the specified order, or [] if ungrouped) and values (a one-element numeric array). '
        'Sort by the group keys; preserve precision.\n')
    # Only trusted implementation text and repr of inert parameters are emitted.
    reference = inspect.getsource(eval_ir)+"\n"+inspect.getsource(reference_rows)+"\n\n"
    reference += f'def compute(base):\n    return reference_rows(base, {item["filename"]!r}, {plan["groups"]!r}, {plan["value"]!r}, {plan["metric"]!r}, {assignments!r})\n'
    oracle = [{"key":k,"values":v} for k,v in expected]
    folder = run/"artifacts"/f'{source["id"]}_{slug}'
    folder.mkdir(parents=True,exist_ok=True)
    recipe = {"id":source["id"],"notebook_sha256":source["sha256"],"cells":plan["cells"],
              "slug":slug,"title":title[:160],"output":output,"template":"reviewed_program",
              "function":"compute","inputs":[item],"oracle_method":"Restricted source AST; independent pandas oracle and stdlib cross-check",
              "oracle_source":"SOURCE_DERIVED","synthesis":"STATIC_SOURCE_SUBFLOW","scientific_relation":"SOURCE_REPRODUCTION",
              "output_schema":{"key":plan["groups"],"values":[f'{plan["metric"]}_{plan["value"]}']}}
    for name, body in {"instruction":instruction,"reference":reference,"oracle":json.dumps(oracle,allow_nan=False)+"\n"}.items():
        data=body.encode()
        if len(data)>65536: raise ValueError("artifact too large")
        file=folder/(name+{"instruction":".txt","reference":".py","oracle":".json"}[name]); file.write_bytes(data)
        recipe[name]={"path":file.relative_to(ROOT).as_posix(),"sha256":sha(data)}
    factory.supported_recipe(recipe)
    factory.synthesize(ROOT,recipe,{item["filename"]:raw})
    return recipe


def generate(state, run, rights, ids=None, limit=1000):
    records=[r for path in rights for r in json.loads(Path(path).read_text())]
    run=run.resolve(); run.mkdir(parents=True,exist_ok=True)
    recipes=[]; audit=[]; seen=set()
    for file in sorted((state/"sources").glob("*.json")):
        try:
            source=json.loads(file.read_text()); nid=source.get("id")
        except (ValueError,OSError,TypeError,AttributeError) as exc:
            audit.append({"source":file.name,"status":"BLOCKED","reason":str(exc)[:300]}); continue
        if ids is not None and nid not in ids: continue
        if source.get("state")!="SOURCE_ACQUIRED" or source.get("code_license",{}).get("status")!="NOTICE_ACQUIRED": continue
        try:
            raw=(state/"notebooks"/(source["sha256"]+".ipynb")).read_bytes()
            if sha(raw)!=source["sha256"]: raise ValueError("notebook checksum mismatch")
            plans=discover(raw)
        except (OSError,ValueError,KeyError,TypeError) as exc:
            audit.append({"id":nid,"status":"BLOCKED","reason":str(exc)}); continue
        if not plans: audit.append({"id":nid,"status":"UNSUPPORTED_OR_NO_SUBFLOW"})
        for plan in plans:
            try:
                rec=build(state,run,source,plan,records); key=rec["slug"]
                if key in seen: continue
                seen.add(key); recipes.append(rec)
                audit.append({"id":nid,"slug":rec["slug"],"status":"SOURCE_CROSS_CHECKED_PENDING_REVIEW"})
            except (OSError,ValueError,KeyError,TypeError,ArithmeticError,ImportError) as exc:
                audit.append({"id":nid,"cell":plan["anchor"],"status":"BLOCKED","reason":str(exc)[:300]})
            if len(recipes)>=limit: break
        if len(recipes)>=limit: break
    for name,data in (("recipes.json",recipes),("static-report.json",{"candidates":len(recipes),"audit":audit,"external_calls":0})):
        dest=run/name; tmp=dest.with_suffix(".tmp"); tmp.write_text(json.dumps(data,indent=2)+"\n"); tmp.replace(dest)
    return recipes


def main():
    p=argparse.ArgumentParser(description=__doc__); p.add_argument("--state",type=Path,required=True); p.add_argument("--run",type=Path,required=True)
    p.add_argument("--rights",type=Path,nargs="+",required=True); p.add_argument("--id",type=int,nargs="+"); p.add_argument("--limit",type=int,default=1000)
    a=p.parse_args(); run=a.run.resolve()
    if (ROOT/"experiments/runs").resolve() not in run.parents or not 1<=a.limit<=10000: p.error("private run and bounded limit required")
    print(json.dumps({"candidates":len(generate(a.state,run,a.rights,a.id,a.limit)),"external_calls":0}))


if __name__=="__main__": main()
