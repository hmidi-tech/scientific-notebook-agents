"""Check a seeded random sample of the frozen 1,064-task collection.

This is a curator-side check for graders who received the private handoff
archive ``SNA-handoff-1064-tasks-20261210.zip``. It needs no model, API key,
GPU or network. In order, it:

1. verifies the archive's SHA-256 and every checksum listed in its
   ``SHA256SUMS``, plus the pinned hash of the inner task archive;
2. extracts only the files it needs into a cache folder, after rejecting
   absolute paths, ``..`` components and symbolic links;
3. selects ``--per-family`` tasks from each of the three diversity families
   with ``--seed`` (the ledger is sorted by task ID first, so the same seed and
   size always give the same tasks, and selection never looks at outcomes);
4. runs each selected reference program twice in the network-less Docker
   sandbox and compares both outputs with the archived reference output;
5. runs the archived evaluator in a separate container on the archived output
   and on wrong or edge-case answers derived from it;
6. prints one line per task and a summary, writes a JSON receipt (task IDs and
   verdicts only, no reference values) and exits with 1 if any check fails.

What this does not show: that a reference is scientifically correct, or how
well a model solves the task. Reference programs run only in the sandbox, and
nothing here is given to a solver.
"""

from __future__ import annotations

import argparse
import errno
import hashlib
import io
import json
import shutil
import stat
import subprocess
import sys
import tempfile
import time
import zipfile
from pathlib import Path, PurePosixPath

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from paper_sandbox_audit import EXPECTED, run_audit  # noqa: E402

ARCHIVE_SHA256 = "ae4a0de28cac8d278073b9acb91b02a6d666c3b8a3140db1288605d233b0eff3"
UNION_SHA256 = "b9e3a284ecff43e29d855b69fc1577550316460b9685a53d23f49462072e0cf6"
TOP = "SNA-handoff-1064"
# Families hold 414, 472 and 178 tasks; a smaller family is taken whole when
# --per-family exceeds its size.
MAX_PER_FAMILY = 472


class CheckError(Exception):
    """A prerequisite or integrity problem, reported without a traceback."""


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def safe_members(archive: zipfile.ZipFile, label: str) -> list[zipfile.ZipInfo]:
    """Reject members that could write outside the target folder."""
    infos = archive.infolist()
    for info in infos:
        name = PurePosixPath(info.filename)
        mode = info.external_attr >> 16
        if name.is_absolute() or ".." in name.parts or "\\" in info.filename:
            raise CheckError(f"{label}: unsafe member path {info.filename!r}")
        if stat.S_ISLNK(mode):
            raise CheckError(f"{label}: symbolic link member {info.filename!r}")
    return infos


def verify_sums(outer: zipfile.ZipFile) -> int:
    """Check every entry of SHA256SUMS against the archive members, in memory."""
    names = set(outer.namelist())
    sums = outer.read(f"{TOP}/SHA256SUMS").decode("utf-8").splitlines()
    checked = 0
    for line in sums:
        if not line.strip():
            continue
        expected, name = line.split(maxsplit=1)
        member = f"{TOP}/{name.strip().lstrip('*')}"
        if member not in names:
            raise CheckError(f"SHA256SUMS lists a missing file: {name}")
        digest = hashlib.sha256()
        with outer.open(member) as stream:
            for block in iter(lambda: stream.read(1 << 20), b""):
                digest.update(block)
        if digest.hexdigest() != expected:
            raise CheckError(f"Checksum mismatch for {name}")
        checked += 1
    return checked


def extract(archive: zipfile.ZipFile, members: list[zipfile.ZipInfo], target: Path) -> None:
    for info in members:
        archive.extract(info, target)


def unpack_verified_archive(archive_path: Path, target: Path) -> dict:
    curator = target / TOP / "curator"
    with zipfile.ZipFile(archive_path) as outer:
        safe_members(outer, archive_path.name)
        checked = verify_sums(outer)
        print(f"All {checked} entries of SHA256SUMS match.", flush=True)
        wanted = {f"{TOP}/evidence-ledger.PRIVATE.csv", f"{TOP}/SHA256SUMS"}
        extract(outer, [i for i in outer.infolist() if i.filename in wanted], target)
        curator_bytes = outer.read(f"{TOP}/curator-PRIVATE.zip")
    with zipfile.ZipFile(io.BytesIO(curator_bytes)) as inner:
        members = safe_members(inner, "curator-PRIVATE.zip")
        evaluation = [i for i in members if i.filename.startswith("evaluation/")]
        extract(inner, evaluation, curator)
        union_bytes = inner.read("1064-task-diversified-union.zip")
    if hashlib.sha256(union_bytes).hexdigest() != UNION_SHA256:
        raise CheckError("Inner task archive 1064-task-diversified-union.zip has the wrong SHA-256")
    with zipfile.ZipFile(io.BytesIO(union_bytes)) as union:
        members = safe_members(union, "1064-task-diversified-union.zip")
        extract(
            union,
            [i for i in members if i.filename.startswith("matched_tasks/")],
            curator / "union",
        )
    info = {
        "archive_sha256": ARCHIVE_SHA256,
        "sha256sums_entries_checked": checked,
        "union_zip_sha256": UNION_SHA256,
        "extracted_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
    }
    (target / "VERIFIED.json").write_text(json.dumps(info, indent=2) + "\n")
    return info


def prepare(archive_path: Path, cache: Path) -> tuple[Path, Path, dict]:
    """Verify the archive and publish a complete cache entry in one rename."""
    if not archive_path.is_file():
        raise CheckError(
            f"Archive not found: {archive_path}\n"
            "Ask the authors for SNA-handoff-1064-tasks-20261210.zip (see README)."
        )
    print(f"Verifying {archive_path.name} (SHA-256) ...", flush=True)
    digest = sha256_file(archive_path)
    if digest != ARCHIVE_SHA256:
        raise CheckError(
            f"Archive SHA-256 is {digest}, expected {ARCHIVE_SHA256}.\n"
            "This is not the frozen handoff archive, or the download is incomplete."
        )
    target = cache / ARCHIVE_SHA256[:16]
    marker = target / "VERIFIED.json"
    handoff, curator = target / TOP, target / TOP / "curator"
    if marker.is_file():
        info = json.loads(marker.read_text())
        print(f"Using the verified extraction in {target}", flush=True)
        return handoff, curator, info
    cache.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".handoff-", dir=cache) as directory:
        staging = Path(directory)
        info = unpack_verified_archive(archive_path, staging)
        try:
            staging.rename(target)
        except OSError as error:
            if error.errno not in (errno.EEXIST, errno.ENOTEMPTY) or not marker.is_file():
                raise CheckError(
                    f"Could not publish the verified cache at {target}: {error}. "
                    "Use a different directory with --cache."
                ) from error
            info = json.loads(marker.read_text())
    print(f"Verified files available in {target}", flush=True)
    return handoff, curator, info


def check_docker(image: str) -> None:
    if shutil.which("docker") is None:
        raise CheckError("Docker is required: the reference programs run only in the sandbox.")
    server = subprocess.run(
        ["docker", "version", "--format", "{{.Server.Version}}"], capture_output=True, text=True
    )
    if server.returncode != 0:
        raise CheckError("The Docker daemon is not reachable. Start Docker and retry.")
    found = subprocess.run(["docker", "image", "inspect", image], capture_output=True, text=True)
    if found.returncode != 0:
        raise CheckError(
            f"Docker image {image!r} is not available locally (it is never pulled).\n"
            "Build it with: docker build -t sna-sci:v3 -f docker/sna-sci.Dockerfile docker/"
        )


def task_line(row: dict) -> tuple[str, bool]:
    controls = row["controls"]
    bad = sorted(c for c, v in controls.items() if v is not EXPECTED[c])
    expected_count = len(controls) - len(bad)
    if "positive" not in controls:
        bad.append("missing positive control")
    statuses = "/".join(r["status"] for r in row["runs"])
    ok = row["repeatable"] and row["matches_archived_gold"] and not bad
    text = (
        f"{'PASS' if ok else 'FAIL'}  {row['diversity_family']:<31} {row['task_id']}\n"
        f"      runs {statuses}, identical {row['repeatable']}, matches archive "
        f"{row['matches_archived_gold']}, controls {expected_count}/{len(controls)}"
        + (f" (unexpected: {', '.join(bad)})" if bad else "")
    )
    return text, ok


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Re-check a seeded random sample of the frozen 1,064-task collection "
        "in the Docker sandbox (no models, no network).",
        epilog="Example: bash examples/check_random_tasks.sh --archive "
        '"/path/to/SNA-handoff-1064-tasks-20261210.zip" --seed 42 --per-family 2',
    )
    parser.add_argument("--archive", type=Path, required=True, help="path to the handoff ZIP")
    parser.add_argument("--seed", type=int, default=42, help="random seed (default 42)")
    parser.add_argument(
        "--per-family",
        type=int,
        default=2,
        help=f"tasks per diversity family, 1-{MAX_PER_FAMILY} (default 2, i.e. 6 tasks)",
    )
    parser.add_argument(
        "--image", default="sna-sci:v3", help="local sandbox image (default sna-sci:v3)"
    )
    parser.add_argument("--timeout", type=int, default=120, help="seconds per container run")
    parser.add_argument(
        "--cache",
        type=Path,
        default=ROOT / ".local" / "handoff-cache",
        help="where verified files are extracted (default .local/handoff-cache, ignored by Git)",
    )
    parser.add_argument(
        "--output", type=Path, default=ROOT / ".local" / "random_check", help="receipt folder"
    )
    args = parser.parse_args(argv)
    if not 1 <= args.per_family <= MAX_PER_FAMILY:
        parser.error(f"--per-family must be between 1 and {MAX_PER_FAMILY}")
    if args.timeout < 1:
        parser.error("--timeout must be positive")

    try:
        check_docker(args.image)
        handoff, curator, archive_info = prepare(args.archive.expanduser().resolve(), args.cache)
    except CheckError as error:
        print(f"ERROR: {error}", file=sys.stderr)
        return 2

    print(
        f"\nSeed {args.seed}, {args.per_family} task(s) per family, image {args.image}\n",
        flush=True,
    )
    outcomes: list[bool] = []

    def progress(row: dict) -> None:
        text, ok = task_line(row)
        outcomes.append(ok)
        print(text, flush=True)

    started = time.time()
    result = run_audit(
        handoff, curator, args.image, args.per_family, args.seed, args.timeout, progress=progress
    )
    seconds = time.time() - started
    passed = sum(outcomes)
    failed_controls = {
        c: v["unexpected_task_ids"]
        for c, v in result["controls"].items()
        if v["unexpected_task_ids"]
    }
    receipt = {
        "check": "seeded random sample of the frozen 1,064-task collection",
        "seed": args.seed,
        "per_family": args.per_family,
        "archive": archive_info,
        "tasks_passed": passed,
        "tasks_checked": len(outcomes),
        "seconds": round(seconds, 1),
        "verdict": "PASS" if outcomes and passed == len(outcomes) else "FAIL",
        "does_not_show": "scientific correctness of references or model-solving performance",
        "audit": result,
    }
    stamp = time.strftime("%Y%m%dT%H%M%SZ", time.gmtime())
    args.output.mkdir(parents=True, exist_ok=True)
    prefix = f"{stamp}-seed{args.seed}-n{args.per_family}-"
    out = Path(tempfile.mkdtemp(prefix=prefix, dir=args.output))
    (out / "receipt.json").write_text(json.dumps(receipt, indent=2) + "\n")

    print(f"\n{passed}/{len(outcomes)} tasks passed in {seconds:.0f} s.")
    for name, row in result["controls"].items():
        if row["applicable"]:
            print(f"  control {name:<17} {row['as_expected']}/{row['applicable']} as expected")
    if failed_controls:
        print(f"Unexpected evaluator verdicts: {failed_controls}")
    print(f"Receipt: {out / 'receipt.json'}")
    print(f"RANDOM CHECK {receipt['verdict']} (seed {args.seed}; no model calls)")
    return 0 if receipt["verdict"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
