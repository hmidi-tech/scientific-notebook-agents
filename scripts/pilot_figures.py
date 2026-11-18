"""Plot measured native controls and archived corpus counts using existing matplotlib."""

import argparse
import csv
import hashlib
import json
import os
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--native", type=Path, required=True)
    parser.add_argument("--corpus", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    os.environ["MPLCONFIGDIR"] = str(root / ".local/matplotlib")
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.colors import ListedColormap

    root = Path(__file__).resolve().parents[1]
    out = args.output.resolve()
    if not out.is_relative_to(root) or out.exists():
        raise ValueError("Fresh project-local figure directory required")
    out.mkdir(parents=True)
    native = json.loads(args.native.read_text())
    corpus = json.loads(args.corpus.read_text())
    policies = [
        "coordinate_only_rmsd_0.1A",
        "geometry_aware_rmsd_0.001A",
        "record_preserving_rmsd_0.001A",
    ]
    controls = native["controls"]
    if len(controls) != native["planned_controls"] or any(
        c["native"]["validation_status"] != "TESTED_REAL" for c in controls
    ):
        raise ValueError("Complete measured controls required for this figure")
    rows = []
    for c in controls:
        rows.append(
            {
                "control": c["control_id"],
                "expected": c["expected_verdict"],
                "native": c["native"]["evaluation_pass"],
                **{p: c["independent_policies"][p]["passed"] for p in policies},
                "basis": c["label_basis"],
                "evidence": "REAL_INPUT_AUTHORED_CONTROL",
            }
        )
    with (out / "native-controls.csv").open("x", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    plt.rcParams.update({"font.size": 10, "svg.fonttype": "none"})
    fig, ax = plt.subplots(figsize=(9, 8))
    values = [[int(r[k]) for k in ["native", *policies]] for r in rows]
    ax.imshow(values, cmap=ListedColormap(["#e7b8b2", "#8bc6b1"]), vmin=0, vmax=1, aspect="auto")
    ax.set_xticks(range(4), ["Native D3", "Coordinate", "Geometry", "Records"])
    ax.xaxis.tick_top()
    labels = [
        r["control"].replace("_", " ") + (" *" if r["expected"] == "REVIEW_REQUIRED" else "")
        for r in rows
    ]
    ax.set_yticks(range(len(rows)), labels)
    for i, row in enumerate(values):
        for j, value in enumerate(row):
            ax.text(j, i, "Accept" if value else "Reject", ha="center", va="center", fontsize=8)
    ax.set_title(
        "Task 95: observed verifier decisions\n"
        "21 authored controls on real inputs; no agent attempts",
        pad=35,
    )
    fig.text(
        0.02,
        0.015,
        "* Scientific label requires review. Colors show decisions, not correctness.\n"
        "Independent policies are experimental; human scientific review is NOT_RUN.",
        fontsize=9,
    )
    fig.tight_layout(rect=(0, 0.06, 1, 1))
    for extension in ("svg", "pdf", "png"):
        fig.savefig(out / f"task95-decisions.{extension}", dpi=180)
    plt.close(fig)

    all_flags = next(
        f for f in corpus["funnels"] if f["definition_id"] == "zenodo_8226725_all_flags"
    )
    alternative = next(
        f for f in corpus["funnels"] if f["definition_id"] == "zenodo_8226725_null_reason"
    )
    clean = [s["distinct_notebooks"] for s in all_flags["stages"]]
    exploratory = [s["distinct_notebooks"] for s in alternative["stages"]]
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.5), gridspec_kw={"width_ratios": [1, 1.2]})
    axes[0].barh([2, 1, 0], clean, color=["#8798ab", "#357c93", "#236955"])
    axes[0].set_yticks(
        [2, 1, 0], ["Stored notebooks", "Clean-finished flags", "Identical-output flags"]
    )
    axes[0].set_xscale("log")
    axes[0].set_xlim(100, 70000)
    axes[0].set_xlabel("Distinct notebooks (log scale)")
    for y, n in zip([2, 1, 0], clean, strict=True):
        axes[0].text(n * 1.1, y, f"{n:,}", va="center")
    counts = clean[1:]
    extra = [a - b for a, b in zip(exploratory[1:], counts, strict=True)]
    axes[1].barh([1, 0], counts, color="#357c93", label="Clean-finished")
    axes[1].barh([1, 0], extra, left=counts, color="#e4ac68", label="Timeout-marked")
    axes[1].set_yticks([1, 0], ["NULL reason", "NULL reason\n+ zero differences"])
    axes[1].set_xlim(0, 1550)
    for y, n, timeout in zip([1, 0], exploratory[1:], extra, strict=True):
        axes[1].text(n + 25, y, f"{n:,}\n({timeout} timeout)", va="center", fontsize=9)
    axes[1].set_xlabel("Distinct notebooks")
    axes[1].legend(loc="lower right", fontsize=8)
    fig.suptitle("Zenodo 8226725: archived execution metadata, not fresh reruns")
    fig.tight_layout()
    for extension in ("svg", "pdf", "png"):
        fig.savefig(out / f"zenodo-counts.{extension}", dpi=180)
    plt.close(fig)
    with (out / "funnel.csv").open("x", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(
            ["definition", "stage", "distinct_notebooks", "denominator_total", "evidence"]
        )
        for funnel in (all_flags, alternative):
            for stage in funnel["stages"]:
                writer.writerow(
                    [
                        funnel["definition_id"],
                        stage["name"],
                        stage["distinct_notebooks"],
                        stage["denominator_total"],
                        "REAL_METADATA_ANALYSIS",
                    ]
                )

    def hashes(paths):
        return {str(p.relative_to(root)): hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}

    receipt = {
        "sources": hashes([args.native.resolve(), args.corpus.resolve(), Path(__file__).resolve()]),
        "artifacts": hashes(sorted(out.glob("*"))),
        "matplotlib": matplotlib.__version__,
        "limitations": "No population estimate, model comparison or fresh notebook execution",
    }
    (out / "figure-provenance.json").write_text(json.dumps(receipt, indent=2) + "\n")
    print(f"Wrote measured figures and tables to {out}")


if __name__ == "__main__":
    main()
