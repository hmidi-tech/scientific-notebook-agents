"""Conservative def/use hints, not a proof of Jupyter cell independence."""

import ast
import builtins
import hashlib
import json
from pathlib import Path


def audit_notebook(path: Path) -> dict:
    raw_bytes = path.read_bytes()
    notebook = json.loads(raw_bytes)
    if notebook.get("nbformat") != 4 or not isinstance(notebook.get("cells"), list):
        raise ValueError("Expected nbformat 4 notebook")
    providers: dict[str, int] = {}
    cells = []
    for index, cell in enumerate(notebook["cells"]):
        source = cell.get("source", "")
        if isinstance(source, list):
            source = "".join(source)
        item = {
            "index": index,
            "cell_id": cell.get("id"),
            "cell_type": cell.get("cell_type"),
            "source_sha256": hashlib.sha256(source.encode()).hexdigest(),
            "execution_status": "NOT_RUN",
            "independence": "UNPROVEN",
        }
        if cell.get("cell_type") != "code":
            cells.append(item)
            continue
        item["stored_execution_count"] = cell.get("execution_count")
        item["stored_output_count"] = len(cell.get("outputs", []))
        try:
            tree = ast.parse(source)
        except SyntaxError:
            item["parse_status"] = "UNSUPPORTED_SYNTAX_OR_MAGIC"
            cells.append(item)
            continue
        definitions, uses, imports, calls = set(), set(), set(), set()
        flags = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Name):
                if isinstance(node.ctx, (ast.Store, ast.Del)):
                    definitions.add(node.id)
                elif isinstance(node.ctx, ast.Load):
                    uses.add(node.id)
            elif isinstance(node, (ast.Import, ast.ImportFrom)):
                for alias in node.names:
                    definitions.add(alias.asname or alias.name.split(".")[0])
                    imports.add(
                        (node.module or "") if isinstance(node, ast.ImportFrom) else alias.name
                    )
            elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                definitions.add(node.name)
                flags.add("SCOPES_APPROXIMATED")
            elif isinstance(node, ast.Call):
                calls.add(ast.unparse(node.func))
        if any("random" in name for name in imports | calls):
            flags.add("RANDOMNESS_REQUIRES_RUN_TO_RUN_CHECK")
        if any(name.endswith("seed") for name in calls):
            flags.add("SEED_CALL_PRESENT_NOT_A_DETERMINISM_PROOF")
        if calls:
            flags.add("CALLS_MAY_HAVE_SIDE_EFFECTS_OR_HIDDEN_STATE")
        if any(name in {"eval", "exec", "globals", "locals"} for name in calls):
            flags.add("DYNAMIC_STATE")
        if any(isinstance(node, ast.Raise) for node in ast.walk(tree)):
            flags.add("RAISE_PRESENT")
        # Augmented assignment reads a previous value even though AST uses Store.
        uses.update(
            node.target.id
            for node in ast.walk(tree)
            if isinstance(node, ast.AugAssign) and isinstance(node.target, ast.Name)
        )
        prior_uses = uses & providers.keys()
        unresolved = uses - providers.keys() - definitions - set(dir(builtins))
        literal_reads = [
            node.args[0].value
            for node in ast.walk(tree)
            if isinstance(node, ast.Call)
            and isinstance(node.func, ast.Name)
            and node.func.id == "open"
            and node.args
            and isinstance(node.args[0], ast.Constant)
            and isinstance(node.args[0].value, str)
        ]
        item.update(
            parse_status="PARSED",
            defines=sorted(definitions),
            uses=sorted(uses),
            depends_on_cells=sorted({providers[name] for name in prior_uses}),
            unresolved_names=sorted(unresolved),
            imports=sorted(imports),
            flags=sorted(flags),
            literal_open_paths=literal_reads,
        )
        # Record only observed textual providers; execution ordering may differ.
        providers.update({name: index for name in definitions})
        cells.append(item)
    return {
        "notebook_sha256": hashlib.sha256(raw_bytes).hexdigest(),
        "metadata": notebook.get("metadata", {}),
        "execution_status": "NOT_RUN",
        "cells": cells,
        "limitations": [
            "AST scope/order heuristic",
            "Side effects and dynamic dependencies unknown",
            "Stored outputs are not evidence of a new execution",
        ],
    }
