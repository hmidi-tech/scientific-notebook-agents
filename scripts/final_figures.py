"""Render the manuscript's Task 95 decision comparison from its checked receipt."""

import argparse
import hashlib
import json
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
from matplotlib import pyplot as plt

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from scientific_notebook_agents.safety import project_output  # noqa: E402

REVIEW = ROOT / "reports/task95-20261118/scientific-review-v1.json"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    output = project_output(parser.parse_args().output)
    data = REVIEW.read_bytes()
    rows = json.loads(data)["comparison"]
    categories = ("ACCEPT", "REJECT", "REVIEW_REQUIRED")
    labels = ("Positive (2)", "Authored negative (17)", "Review required (2)")
    output.mkdir(parents=True, exist_ok=False)
    plt.rcParams.update({"font.size": 9, "svg.hashsalt": "task95-review-v1", "pdf.fonttype": 42})
    fig, ax = plt.subplots(figsize=(4.0, 2.3), layout="constrained")
    for name, offset, color, legend in (
        ("native", -0.175, "#4F6081", "Native D3"),
        ("strict", 0.175, "#A65D26", "Task 95 strict v1"),
    ):
        counts = [
            sum(r["count"] for r in rows if r["label"] == k and r[name] == "ACCEPT")
            for k in categories
        ]
        bars = ax.barh(
            [i + offset for i in range(3)], counts, height=0.32, color=color, label=legend
        )
        ax.bar_label(bars, labels=[str(n) for n in counts], padding=4)
    ax.set_yticks(range(3), labels)
    ax.invert_yaxis()
    ax.set(xlim=(0, 5), xticks=range(6), xlabel="Accepted controls")
    ax.set_axisbelow(True)
    ax.grid(axis="x", alpha=0.26)
    ax.spines[["left", "top", "right"]].set_visible(False)
    fig.legend(loc="outside upper center", frameon=False, fontsize=8, ncol=2)
    fig.savefig(output / "task95-acceptances.pdf", metadata={"CreationDate": None})
    fig.savefig(output / "task95-acceptances.png", dpi=240)
    fig.savefig(output / "task95-acceptances.svg", metadata={"Date": None})
    plt.close(fig)
    digest = lambda content: hashlib.sha256(content).hexdigest()  # noqa: E731
    figures = {p.name: digest(p.read_bytes()) for p in sorted(output.iterdir())}
    provenance = {
        "input": str(REVIEW.relative_to(ROOT)),
        "input_sha256": digest(data),
        "source_sha256": digest(Path(__file__).read_bytes()),
        "matplotlib": matplotlib.__version__,
        "outputs_sha256": figures,
    }
    (output / "figure-provenance.json").write_text(json.dumps(provenance, indent=2) + "\n")


if __name__ == "__main__":
    main()
