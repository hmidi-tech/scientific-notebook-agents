"""Audit retrieved pinned notebook source without executing any notebook code."""

import argparse
import ast
import hashlib
import json
import posixpath
import sys
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from scientific_notebook_agents.notebooks.audit import audit_notebook  # noqa: E402
from scientific_notebook_agents.safety import project_output  # noqa: E402


def audit(sample_path, retrieved, output):
    samples = json.loads(sample_path.read_text())["sample_design"]["candidates"]
    records = []
    for category, data in samples.items():
        row = data["rows"][0]
        notebook_id = row["notebook_id"]
        private_file = retrieved / f"notebook-{notebook_id}.ipynb"
        tree = json.loads((retrieved / f"tree-{notebook_id}.json").read_text())
        if tree.get("truncated") or tree["sha"] != row["repository_commit"]:
            raise ValueError("Complete tree at the pinned commit required")
        raw = private_file.read_bytes()
        tree_entry = next(e for e in tree["tree"] if e["path"] == row["notebook_path"])
        git_blob = hashlib.sha1(f"blob {len(raw)}\0".encode() + raw).hexdigest()
        if git_blob != tree_entry["sha"]:
            raise ValueError("Retrieved bytes differ from pinned Git blob")
        notebook = json.loads(raw)
        inspected = audit_notebook(private_file)
        sources = ["".join(cell.get("source", [])) for cell in notebook["cells"]]
        syntax = []
        reads = []
        for index, cell in enumerate(notebook["cells"]):
            if cell["cell_type"] != "code":
                continue
            try:
                parsed = ast.parse(sources[index])
            except SyntaxError as exc:
                syntax.append(
                    {
                        "cell_index": index,
                        "line": exc.lineno,
                        "error": exc.msg,
                        "magic_present": "%" in sources[index],
                    }
                )
                continue
            for node in ast.walk(parsed):
                if (
                    isinstance(node, ast.Call)
                    and node.args
                    and isinstance(node.args[0], ast.Constant)
                    and isinstance(node.args[0].value, str)
                    and any(
                        word in ast.unparse(node.func).lower() for word in ("read", "load", "open")
                    )
                ):
                    value = node.args[0].value
                    resolved = posixpath.normpath(
                        posixpath.join(posixpath.dirname(row["notebook_path"]), value)
                    )
                    reads.append(
                        {
                            "cell_index": index,
                            "call": ast.unparse(node.func),
                            "path": value,
                            "absolute": value.startswith("/"),
                            "exact_relative_path_in_tree": resolved
                            in {e["path"] for e in tree["tree"]},
                        }
                    )
        record = {
            "notebook_id": notebook_id,
            "category": category,
            "repository": row["repository"],
            "commit": row["repository_commit"],
            "notebook_path": row["notebook_path"],
            "source_url": f"https://github.com/{row['repository']}/blob/{row['repository_commit']}/{row['notebook_path']}",
            "bytes": len(raw),
            "sha256": hashlib.sha256(raw).hexdigest(),
            "git_blob_sha1": git_blob,
            "pinned_blob_match": True,
            "archived_source_sha1": row["upstream_source_sha1"],
            "archived_source_sha1_semantics": "Not assumed to be a raw-file or Git-blob digest",
            "cell_types": dict(Counter(c["cell_type"] for c in notebook["cells"])),
            "kernel": notebook.get("metadata", {}).get("kernelspec"),
            "language": notebook.get("metadata", {}).get("language_info"),
            "static_syntax_findings": syntax,
            "literal_file_reads": reads,
            "unresolved_names_by_cell": {
                str(c["index"]): c["unresolved_names"]
                for c in inspected["cells"]
                if c.get("unresolved_names")
            },
            "static_audit": inspected,
            "execution_status": "NOT_RUN",
            "recovery_status": "NOT_RUN",
            "environment_reconstruction": "NOT_RUN",
            "scientific_output_comparison": "NOT_RUN",
            "repository_license_archived": row["repository_license_key"],
            "data_rights": "UNKNOWN",
            "redistribution": "BLOCKED_FOR_RIGHTS",
        }
        if notebook_id == 18:
            fixed = sources[0].replace("entrez_ids.csv'')", "entrez_ids.csv')")
            if fixed == sources[0]:
                raise ValueError("Expected inspected malformed quote absent")
            ast.parse(fixed)
            record["static_repair_probe"] = {
                "intervention": "Remove one extra quote in the first cell's CSV filename literal",
                "result": "AST_PARSE_PASS_ONLY",
                "execution_status": "NOT_RUN",
                "before_sha256": hashlib.sha256(sources[0].encode()).hexdigest(),
                "after_sha256": hashlib.sha256(fixed.encode()).hexdigest(),
                "scientific_validity": "UNASSESSED",
            }
            record["blockers"] = [
                "First code cell has an unterminated string literal",
                "Pinned setup.py lists os as an install requirement "
                "and a pmCADRE_code package path",
                "Metabolic models/data rights and transitive scientific dependencies need review",
            ]
        elif notebook_id == 1727:
            record["blockers"] = [
                "Absolute author-machine CSV paths unavailable",
                "Cell 2 uses r2t without a prior textual definition; stored state may differ",
                "Pinned tree contains no license file; data rights unresolved",
            ]
        else:
            record["blockers"] = [
                "CANA 0.2.0 setup requires Cython-compiled extensions and unpinned dependencies",
                "Attractor-driver and brute-force control searches need a reviewed runtime budget",
                "Biological input rights and method-level acceptance remain unverified",
            ]
        records.append(record)
    result = {
        "schema_version": 1,
        "evidence_type": "STATIC_SOURCE_INSPECTION",
        "created_utc": datetime.now(UTC).isoformat(),
        "script_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "sample_receipt": str(sample_path.relative_to(ROOT)),
        "sample_sha256": hashlib.sha256(sample_path.read_bytes()).hexdigest(),
        "sampling_changed": False,
        "notebooks_inspected": len(records),
        "notebooks": records,
        "baseline_execution": "NOT_RUN",
        "recovery_execution": "NOT_RUN",
        "recovery_rate": None,
    }
    output = project_output(output)
    with output.open("x") as stream:
        json.dump(result, stream, indent=2, allow_nan=False)
        stream.write("\n")
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sample", type=Path, required=True)
    parser.add_argument("--retrieved", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    receipt = audit(project_output(args.sample), project_output(args.retrieved), args.output)
    print(f"Inspected {receipt['notebooks_inspected']} pinned notebooks; executions NOT_RUN")
