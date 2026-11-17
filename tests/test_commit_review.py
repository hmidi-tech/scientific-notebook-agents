import json
import subprocess
import sys

from scientific_notebook_agents.safety import PROJECT_ROOT


def run_review(manifest):
    return subprocess.run(
        [sys.executable, "scripts/review_initial_commit.py", "--manifest", str(manifest)],
        cwd=PROJECT_ROOT,
        capture_output=True,
        text=True,
        timeout=10,
    )


def test_review_reports_token_location_without_revealing_value(tmp_path):
    candidate = tmp_path / "candidate.txt"
    secret = "ghp_" + "a" * 36
    candidate.write_text(secret)
    # .local is intentionally ignored; exercise content scanning through an
    # explicitly nonignored authored test file, then restore it without mutation.
    source = PROJECT_ROOT / "tests/test_commit_review.py"
    manifest = tmp_path / "safe-list.txt"
    manifest.write_text(str(source.relative_to(PROJECT_ROOT)) + "\n")
    result = run_review(manifest)
    assert result.returncode == 0
    assert json.loads(result.stdout)["findings"] == []
    # Load the standalone review function and use only a synthetic ignore response.
    import importlib.util

    spec = importlib.util.spec_from_file_location(
        "commit_review", PROJECT_ROOT / "scripts/review_initial_commit.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    original_root = module.ROOT
    module.ROOT = tmp_path
    try:
        # Git remains the real local repository; force its ignore result only,
        # so the credential-reporting boundary can be tested on disposable data.
        from unittest.mock import patch

        with patch.object(
            module.subprocess, "run", return_value=subprocess.CompletedProcess([], 1, "", "")
        ):
            manifest.write_text("candidate.txt\n")
            report = module.review(manifest)
    finally:
        module.ROOT = original_root
    encoded = json.dumps(report)
    assert report["review_status"] == "REVIEW_REQUIRED"
    assert report["findings"][0]["category"] == "GITHUB_TOKEN"
    assert secret not in encoded


def test_review_rejects_traversal_and_zone_metadata(tmp_path):
    manifest = tmp_path / "unsafe-list.txt"
    manifest.write_text("../outside.txt\nREADME.md:Zone.Identifier\n")
    result = run_review(manifest)
    assert result.returncode == 2
    categories = {item["category"] for item in json.loads(result.stdout)["findings"]}
    assert categories == {"UNSAFE_PATH", "IGNORED_OR_METADATA_FILE"}
