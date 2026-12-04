"""Apply bounded mechanical repairs with the original numerical oracle intact."""

import ast
import re
from pathlib import PurePosixPath


def classification(reason):
    categories = {
        "Input rights": "RIGHTS_UNRESOLVED",
        "license": "RIGHTS_UNRESOLVED",
        "cached-only": "CACHE_MISS",
        "Cached-only": "CACHE_MISS",
        "ModuleNotFoundError": "MISSING_DEPENDENCY",
        "FileNotFoundError": "FILE_PATH",
        "AttributeError": "UNSUPPORTED_API",
        "SyntaxError": "SYNTAX",
        "JSONDecodeError": "OUTPUT_FORMAT",
        "pred_results": "OUTPUT_FORMAT",
        "Run output": "OUTPUT_FORMAT",
        "independent oracle": "NUMERICAL_VALIDATION",
        "TimeoutExpired": "TIMEOUT",
    }
    return next(
        (category for marker, category in categories.items() if marker in reason), "OTHER_FAILURE"
    )


def repair(program, recipe, reason):
    missing = re.search(r"FileNotFoundError:[^\n]*: ['\"]([^'\"\n]+)['\"]", reason)
    tree = ast.parse(program)
    changes = {}
    category = classification(reason)
    if missing and not PurePosixPath(missing[1]).is_absolute():
        approved = [
            item["filename"] for item in recipe["inputs"] if item.get("source_path") == missing[1]
        ]
        if len(approved) == 1:
            changes[missing[1]] = f"benchmark/datasets/{approved[0]}"
    if category in {"FILE_PATH", "OUTPUT_FORMAT"} and recipe["output"] in reason:
        result = recipe["output"]
        changes[f"results/{result}"] = f"pred_results/{result}"
    modified = False
    for node in ast.walk(tree):
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            if node.value in changes:
                node.value = changes[node.value]
                modified = True
        if (
            isinstance(node, ast.Attribute)
            and isinstance(node.value, ast.Name)
            and node.attr == "trapz"
            and "module 'numpy' has no attribute 'trapz'" in reason
            and any(
                isinstance(item, ast.Import)
                and any(
                    alias.name == "numpy" and (alias.asname or alias.name) == node.value.id
                    for alias in item.names
                )
                for item in tree.body
            )
        ):
            node.attr = "trapezoid"
            modified = True
    return (ast.unparse(tree) + "\n").encode() if modified else None
