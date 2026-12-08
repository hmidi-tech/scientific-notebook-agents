"""Build the versioned private mass-candidate delivery from verified receipts."""

import gzip
import os
import shutil
import tarfile
from pathlib import Path

from scripts import zenodo_task_factory as factory
from scripts.zenodo_mass_inventory import OUTPUT


def archive(source, output):
    def normalize(member):
        member.mtime = member.uid = member.gid = 0
        member.uname = member.gname = ""
        return member

    with output.open("xb") as stream, gzip.GzipFile(fileobj=stream, mode="wb", mtime=0) as zipped:
        with tarfile.open(fileobj=zipped, mode="w") as bundle:
            for child in sorted(source.iterdir()):
                bundle.add(child, child.name, filter=normalize)


def main():
    os.umask(0o077)
    root = factory.private_root(OUTPUT)
    delivery = root / "delivery-v2"
    delivery.mkdir(mode=0o700, exist_ok=False)
    previous = factory.ROOT / ".local/intake12-team-delivery/team-curator"
    for line in (previous / "SHA256SUMS").read_text().splitlines():
        digest, name = line.split("  ", 1)
        assert factory.batch.sha((previous / name).read_bytes()) == digest
    curator = delivery / "curator"
    shutil.copytree(previous, curator, ignore=shutil.ignore_patterns("SHA256SUMS", "README.md"))
    crc = curator / "stage-g" / "crc-online-repaired"
    with tarfile.open(root / "crc-stage-g-repaired.tar.gz") as source:
        assert all(
            (item.isfile() or item.isdir())
            and not Path(item.name).is_absolute()
            and ".." not in Path(item.name).parts
            for item in source.getmembers()
        )
        source.extractall(crc, filter="data")
    report = factory.read(crc / "report.json")
    assert report["status"] == "VALIDATED" and report["tasks"][0]["stage_g"]["controls"] == 8
    shutil.copyfile(factory.ROOT / "docs/SCITAS_MASS_CANDIDATE_HANDOFF.md", curator / "README.md")
    shutil.copyfile(root / "dashboard.json", curator / "mass-dashboard.json")
    stage_g = list((curator / "stage-g").glob("*/curator/matched_tasks/*/task-manifest.json"))
    assert len({p.parent.name for p in stage_g}) == 36

    blinded = delivery / "blinded"
    prepared = []
    for manifest in sorted(stage_g):
        config = factory.read(manifest)
        source = config["source"]
        if (
            config.get("synthesis") not in {"CURATOR_REVIEWED", "SOURCE_GROUNDED_EXTRACTION"}
            or source["code_license"].get("type") != "ZENODO_RECORD_CODE_GRANT"
            or not source["data"]
            or any(item.get("license") != "CC-BY-4.0" for item in source["data"])
        ):
            continue
        task = manifest.parent
        for name, evidence in config["files"].items():
            if name != "task_instruction.txt" and not name.startswith("benchmark/datasets/"):
                continue
            path = Path(name)
            assert not path.is_absolute() and ".." not in path.parts
            data = (task / path).read_bytes()
            assert factory.batch.sha(data) == evidence["sha256"] and len(data) == evidence["bytes"]
            factory.save_blob(blinded / "matched_tasks" / task.name / path, data)
        prepared.append(task.name)
    assert len(prepared) == 21
    factory.atomic_json(
        curator / "blinded-preparation.json",
        {"prepared_inputs": prepared, "independent_solver": "NOT_RUN", "stage_h": "QUEUE_ONLY"},
    )

    review = delivery / "review"
    review.mkdir()
    for name in ("dashboard.json", "local-tabular-candidates.json", "local-compiled-recipes.json"):
        data = factory.read(root / name)
        if name == "local-compiled-recipes.json":
            data = [
                {
                    k: row[k]
                    for k in (
                        "id",
                        "slug",
                        "title",
                        "notebook_sha256",
                        "output_schema",
                        "scientific_relation",
                    )
                }
                for row in data
            ]
        factory.atomic_json(review / name, data)
    shutil.copyfile(curator / "README.md", review / "README.md")
    with (curator / "SHA256SUMS").open("x", encoding="utf-8") as stream:
        for item in sorted(curator.rglob("*")):
            if item.is_file() and item.name != "SHA256SUMS":
                stream.write(
                    f"{factory.batch.sha(item.read_bytes())}  {item.relative_to(curator)}\n"
                )
    for source, name in (
        (curator, "curator"),
        (blinded, "blinded-stage-g"),
        (review, "candidate-review"),
    ):
        archive(source, delivery / f"mass-{name}-v2.tar.gz")
    print(
        {
            "stage_g_curator": len(stage_g),
            "blinded_prepared": len(prepared),
            "delivery": str(delivery),
        }
    )


if __name__ == "__main__":
    main()
