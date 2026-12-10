"""Replay reviewed baselines and numerical repairs with a pinned local image."""

import argparse
import hashlib
import json
import os
import subprocess
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
PROTOCOL = json.loads((HERE / "protocol.json").read_text())
IMAGE_ID = "sha256:52c309a21b8bd0c1537ac0e30213b40bedcae7f3847fa1ca4e7cf57f34057dc2"
OPTIONS = (
    "--pull=never", "--platform=linux/arm64", "--network=none", "--read-only",
    "--cap-drop=ALL", "--security-opt=no-new-privileges", "--pids-limit=96",
    "--memory=768m", "--cpus=1", "--user=65534:65534",
    "--log-driver=none",
    "--tmpfs=/tmp:rw,noexec,nosuid,nodev,mode=1777,size=64m",
    "--env=HOME=/tmp", "--env=MPLCONFIGDIR=/tmp/matplotlib",
    "--env=JUPYTER_RUNTIME_DIR=/tmp/jupyter", "--env=OPENBLAS_NUM_THREADS=1",
)
# These known identifiers appear in the reviewed source. Retain only these in the evidence.
ERROR_DETAILS = {
    11965: ("tqdm", "cuml", "librosa", "pandas", "seaborn"),
    18779: ("pandas", "rpy2", "config", "pickle"),
    22804: ("requests", "networkx", "localhost", "127.0.0.1"),
    1905: ("pandas", "seaborn", "No files", "metadata"),
    7321: ("tifffile", "cv2", "tensorflow", "csbdeep", "skimage", "scipy"),
    18879: ("pandas", "sklearn", "seaborn"),
    6959: ("mlreflect", "tensorflow"),
    12469: ("tqdm", "scipy", "numba", "sodmod", "SodMod", "pandas"),
    7044: ("pandas", "scipy", "seaborn", "sklearn"),
}


def docker(*args, stdin=None, timeout=15):
    result = subprocess.run(
        [os.environ.get("SNA_DOCKER", "docker"), *args],
        input=stdin, capture_output=True, text=True, timeout=timeout, check=False,
    )
    if result.returncode:
        raise subprocess.CalledProcessError(result.returncode, result.args)
    return result.stdout


def local_image_id():
    image = docker("image", "inspect", "--format", "{{.Id}}", IMAGE_ID).strip()
    if image != IMAGE_ID:
        raise ValueError("The local baseline image ID does not match the recorded image")
    return image


def isolated_run(
    image, payload, worker_path=HERE / "worker.py", *, container_seconds=None,
    tmpfs_mib=64, memory_mib=768,
):
    worker = worker_path.read_text(encoding="utf-8")
    name = f"sna-track-b-estimate-{uuid.uuid4().hex}"
    tmpfs = f"--tmpfs=/tmp:rw,noexec,nosuid,nodev,mode=1777,size={tmpfs_mib}m"
    options = tuple(
        tmpfs if option.startswith("--tmpfs=/tmp:") else
        f"--memory={memory_mib}m" if option.startswith("--memory=") else option
        for option in OPTIONS
    )
    container = docker(
        "create", "--name", name, "--interactive", "--label", "sna.track-b=recovery-estimate",
        *options, image, "python", "-I", "-B", "-c", worker,
    ).strip()
    try:
        configuration = json.loads(docker("container", "inspect", container))[0]
        host = configuration["HostConfig"]
        if (
            configuration["Image"] != image or configuration["Mounts"]
            or host["Binds"] or host["NetworkMode"] != "none"
            or not host["ReadonlyRootfs"] or host["Privileged"]
            or host["PidsLimit"] != 96 or host["Memory"] != memory_mib * 1024**2
            or host["NanoCpus"] != 10**9 or host["CapDrop"] != ["ALL"]
            or host["SecurityOpt"] != ["no-new-privileges"]
            or configuration["Config"]["User"] != "65534:65534"
        ):
            raise RuntimeError("The container configuration differs from the execution protocol")
        start = time.monotonic()
        try:
            raw = docker(
                "start", "--attach", "--interactive", container,
                stdin=json.dumps(payload),
                timeout=(container_seconds if container_seconds is not None
                         else PROTOCOL["budgets"]["container_seconds"]),
            )
            result = json.loads(raw)
        except subprocess.TimeoutExpired:
            result = {"status": "CONTAINER_TIMEOUT"}
        except subprocess.CalledProcessError as error:
            result = {
                "status": "CONTAINER_FAILED",
                "exit_code": error.returncode,
            }
        return {**result, "elapsed_seconds": round(time.monotonic() - start, 3)}
    finally:
        docker("container", "rm", "--force", container)


def run_baseline(source, raw, image):
    notebook_id = source["id"]
    record = {"id": notebook_id, "status": "NOT_RUN"}
    if source["source_status"] != "PINNED_VERIFIED":
        return {**record, "reason": "Pinned source unavailable or outside reviewed scope"}
    if notebook_id not in ERROR_DETAILS or source["license_status"] != "PINNED_VERIFIED":
        return {**record, "reason": "Code reuse rights unverified"}
    folder = raw / str(notebook_id)
    notebook_bytes = (folder / "original.ipynb").read_bytes()
    license_bytes = (folder / "LICENSE.upstream").read_bytes()
    if (
        hashlib.sha256(notebook_bytes).hexdigest() != source["source_sha256"]
        or hashlib.sha256(license_bytes).hexdigest() != source["license_sha256"]
    ):
        raise ValueError(f"Pinned artifacts changed for notebook {notebook_id}")
    notebook = json.loads(notebook_bytes)
    cells = [cell for cell in notebook["cells"] if cell["cell_type"] == "code"]
    if len(cells) > PROTOCOL["budgets"]["maximum_code_cells_for_full_notebook_attempt"]:
        return {**record, "reason": "Code cell limit exceeded"}
    excluded = []
    if notebook_id == 12469:
        excluded = [0, 11]
        for index in excluded:
            cells[index]["source"] = ""
    result = isolated_run(image, {
        "mode": "baseline", "notebook": notebook, "cell_seconds": PROTOCOL["budgets"]["cell_seconds"],
    })
    for error in result.get("errors", []):
        message = error.pop("message")
        error["known_detail"] = next(
            (name for name in ERROR_DETAILS[notebook_id] if name in message), None
        )
    return {"id": notebook_id, **result, "omitted_shell_cells": excluded}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("raw", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    image = local_image_id()
    records = json.loads((HERE / "source-receipt.json").read_text())
    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(lambda source: run_baseline(source, args.raw, image), records))
    with args.output.open("x", encoding="utf-8") as stream:
        json.dump({"image": image, "cases": results}, stream, indent=2)
        stream.write("\n")


if __name__ == "__main__":
    main()
