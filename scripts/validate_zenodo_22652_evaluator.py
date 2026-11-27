"""Plan controls offline, then validate an approved generated evaluator in isolated Docker."""

import ast
import hashlib
import json
import os
import re
import shutil
import stat
import time
import uuid
from datetime import UTC, datetime
from pathlib import Path

from scientific_notebook_agents.agents.process import BackendError, run_streamed
from scientific_notebook_agents.safety import contained
from scripts.prepare_zenodo_22652_d3 import (
    D3_PIN,
    PILOT,
    PREDICTION,
    TASK,
    unique_object,
    verify_prediction,
    write_json,
)
from scripts.rehearse_zenodo_22652_stage2 import inspect_image
from scripts.run_zenodo_22652_pinned_stage1 import private_path

IMAGE_REFERENCE = (
    "docker.io/library/python@sha256:"
    "1aaa65a85fda306ffb8b910824d4e93bdce61e212c7e87168123ea3073b41a1a"
)
REFERENCE_SHA256 = "e2c8f62fbe2b90ba13dea07f2f285e45d64e8f3b77025610d953e0cf08ac11bb"
REFERENCE_BYTES = 605
GOLD = Path("benchmark/eval_programs/gold_results/kinematics.json")
WORKER = Path(__file__).with_name("_zenodo_22652_evaluator_worker.py")
CONTAINER_TIMEOUT = 15
WATCHDOG = 20
STREAM_LIMIT = 65_536
MAX_SOURCE = 32_768
CONTROL_RECEIPT = "SYNTHETIC_controls.json"
LABEL = "sna.zenodo22652.evaluator"
SECURITY_OPT = "no-new-privileges=true"
CONTAINER_ARGS = [
    "-i",
    "HOME=/nonexistent",
    "LANG=C.UTF-8",
    "/usr/bin/timeout",
    "--signal=KILL",
    str(CONTAINER_TIMEOUT),
    "/usr/local/bin/python3",
    "-I",
    "-B",
    "/task/runner.py",
]
ALLOWED_IMPORTS = frozenset(
    {
        "__future__",
        "collections",
        "decimal",
        "json",
        "math",
        "os",
        "os.path",
        "pathlib",
        "typing",
    }
)
OS_PATH_HELPERS = frozenset(
    {
        "abspath",
        "basename",
        "dirname",
        "exists",
        "isfile",
        "join",
        "normpath",
    }
)
BLOCKED_NAMES = frozenset(
    {
        "__import__",
        "breakpoint",
        "builtins",
        "compile",
        "delattr",
        "exec",
        "getattr",
        "globals",
        "input",
        "locals",
        "memoryview",
        "setattr",
        "vars",
    }
)
BLOCKED_OPERATIONS = frozenset(
    {
        "chdir",
        "chmod",
        "chown",
        "connect",
        "environ",
        "fork",
        "getenv",
        "glob",
        "iterdir",
        "link_to",
        "mkdir",
        "popen",
        "replace",
        "rename",
        "rglob",
        "rmdir",
        "spawn",
        "symlink_to",
        "system",
        "touch",
        "unlink",
        "write_bytes",
        "write_text",
    }
)


def _digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _check_reference(reference: bytes) -> None:
    if len(reference) != REFERENCE_BYTES or _digest(reference) != REFERENCE_SHA256:
        raise ValueError("Expected the exact archived Stage 2 reference bytes")


def _fixtures(reference: bytes) -> dict[str, bytes | None]:
    _check_reference(reference)
    fixtures = {"correct": reference}
    for name, value in (("near", 5e-13), ("out_of_tolerance", 2e-12)):
        rows = json.loads(reference)
        if rows[0]["time_s"] != 0:
            raise ValueError("Expected a zero-time first frame")
        rows[0]["time_s"] = value
        fixtures[name] = json.dumps(rows, allow_nan=False).encode()
    fixtures["malformed"] = b"[{"
    fixtures["missing"] = None

    def altered(name, edit):
        rows = json.loads(reference)
        edit(rows)
        fixtures[name] = json.dumps(rows, allow_nan=True).encode()

    altered(
        "wrong_velocity", lambda rows: rows[0]["velocity"].__setitem__(0, -rows[0]["velocity"][0])
    )
    altered("wrong_schema", lambda rows: rows[0].pop("velocity"))
    altered("wrong_order", lambda rows: rows.reverse())
    altered("wrong_vector", lambda rows: rows[0]["position"].pop())
    rows = json.loads(reference)
    first = json.dumps(rows[0]).encode()
    rest = json.dumps(rows[1:]).encode()
    fixtures["duplicate_key"] = b'[{"frame": 0, ' + first[1:] + b", " + rest[1:]
    altered("nonfinite", lambda rows: rows[0].__setitem__("time_s", float("nan")))
    altered("noninteger_frame", lambda rows: rows[0].__setitem__("frame", 0.0))
    return fixtures


def prepare_controls(reference: bytes, output: Path) -> dict:
    """Freeze curator-authored cases and verify expectations with both independent references."""
    fixtures = _fixtures(reference)
    output = private_path(output)
    protocol_bytes = (PILOT / "protocol.json").read_bytes()
    protocol = json.loads(protocol_bytes, object_pairs_hook=unique_object)
    if protocol["atol"] != 1e-12 or protocol["rtol"] != 1e-12:
        raise ValueError("Independent verifier tolerances differ from the approved contract")
    output.mkdir(mode=0o700, parents=True, exist_ok=False)
    checks = []
    for index, (control, payload) in enumerate(fixtures.items()):
        prediction = output / control / PREDICTION
        prediction.parent.mkdir(parents=True)
        if payload is not None:
            prediction.write_bytes(payload)
        oracle = None
        error = None
        try:
            oracle = verify_prediction(prediction, protocol)
        except (ValueError, FileNotFoundError) as exc:
            error = type(exc).__name__
        expected = control in {"correct", "near"}
        actual = oracle is not None and oracle["passed"]
        if actual is not expected:
            raise ValueError(f"Independent oracle disagrees with the {control} control")
        checks.append(
            {
                "control": control,
                "expected": expected,
                "mandatory": index < 5,
                "prediction_sha256": _digest(payload) if payload is not None else None,
                "oracle": oracle,
                "oracle_rejection_category": error,
            }
        )
    receipt = {
        "evidence_type": "SYNTHETIC",
        "task": TASK,
        "reference_sha256": REFERENCE_SHA256,
        "reference_bytes": REFERENCE_BYTES,
        "controls": checks,
        "atol": protocol["atol"],
        "rtol": protocol["rtol"],
        "protocol_sha256": _digest(protocol_bytes),
        "oracle_sha256": _digest((PILOT / "verify.py").read_bytes()),
        "evaluator_execution_status": "NOT_RUN",
    }
    write_json(output / CONTROL_RECEIPT, receipt)
    return receipt


def _check_read_call(node: ast.Call, name: str) -> None:
    takes_path = name == "Path" or isinstance(node.func, ast.Name)
    if takes_path:
        paths = list(node.args if name == "Path" else node.args[:1])
        paths.extend(kw.value for kw in node.keywords if kw.arg == "file")
        allowed_paths = {".", PREDICTION.name, "benchmark", "eval_programs", "gold_results"}
        for path in (PREDICTION, GOLD):
            allowed_paths.update({path.as_posix(), path.parent.as_posix()})
        for path in paths:
            if isinstance(path, ast.Constant) and (
                not isinstance(path.value, str) or Path(path.value).as_posix() not in allowed_paths
            ):
                raise ValueError("Evaluator uses an unapproved literal file path")
    if name == "open":
        if any(kw.arg in (None, "opener") for kw in node.keywords):
            raise ValueError("Evaluator open() disallows custom file openers")
        modes = [kw.value for kw in node.keywords if kw.arg == "mode"]
        mode_index = int(takes_path)
        if len(node.args) > mode_index:
            modes.append(node.args[mode_index])
        if any(
            not isinstance(mode, ast.Constant) or mode.value not in ("r", "rt", "rb")
            for mode in modes
        ):
            raise ValueError("Evaluator open() requires read-only mode")


def check_static_evaluator(source: str) -> None:
    """Conservative source check. The runtime boundary remains mandatory."""
    if len(source.encode()) > MAX_SOURCE:
        raise ValueError("Generated evaluator exceeds the source size limit")
    try:
        tree = ast.parse(source)
    except SyntaxError as exc:
        raise ValueError("Generated evaluator is not syntactically valid Python") from exc
    functions = [
        node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == "eval"
    ]
    if len(functions) != 1 or functions[0].decorator_list:
        raise ValueError("Expected one undecorated top-level eval()")
    args = functions[0].args
    if any((args.posonlyargs, args.args, args.kwonlyargs, args.vararg, args.kwarg)):
        raise ValueError("Expected a zero-argument eval()")
    nodes = list(ast.walk(tree))
    literals = {
        Path(node.value).as_posix()
        for node in nodes
        if isinstance(node, ast.Constant) and isinstance(node.value, str)
    }
    for path in (PREDICTION, GOLD):
        if not literals.intersection({path.as_posix(), path.parent.as_posix()}):
            raise ValueError(f"Expected relative evaluator result path {path}")
    os_aliases = {"os"}
    for node in nodes:
        if isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name not in ALLOWED_IMPORTS:
                    raise ValueError(f"Unexpected evaluator import: {alias.name}")
                if alias.name == "os" or alias.name == "os.path" and not alias.asname:
                    os_aliases.add(alias.asname or "os")
        elif isinstance(node, ast.ImportFrom):
            if (
                node.level
                or node.module not in ALLOWED_IMPORTS
                or any(alias.name == "*" or alias.name.startswith("_") for alias in node.names)
                or node.module == "os"
                and any(alias.name != "path" for alias in node.names)
                or node.module == "os.path"
                and any(alias.name not in OS_PATH_HELPERS for alias in node.names)
            ):
                raise ValueError(f"Unexpected evaluator import from {node.module}")
    for node in nodes:
        if isinstance(node, ast.Name) and node.id in BLOCKED_NAMES:
            raise ValueError(f"Unexpected evaluator operation: {node.id}")
        if isinstance(node, ast.Attribute):
            if node.attr.startswith("__") or node.attr in BLOCKED_OPERATIONS:
                raise ValueError(f"Unexpected evaluator operation: {node.attr}")
            if (
                isinstance(node.value, ast.Name)
                and node.value.id in os_aliases
                and node.attr != "path"
            ):
                raise ValueError(f"Unexpected evaluator os operation: {node.attr}")
        if isinstance(node, ast.Call):
            if isinstance(node.func, ast.Name):
                name = node.func.id
            elif isinstance(node.func, ast.Attribute):
                name = node.func.attr
            else:
                continue
            if name in {"Path", "open"}:
                _check_read_call(node, name)
            elif name == "eval" and (
                not isinstance(node.func, ast.Name) or node.args or node.keywords
            ):
                raise ValueError("Dynamic eval is outside the evaluator contract")


def parse_verdict(stdout: str) -> dict:
    result = json.loads(stdout, object_pairs_hook=unique_object)
    if (
        not isinstance(result, dict)
        or set(result) != {"valid", "reason"}
        or type(result["valid"]) is not bool
        or type(result["reason"]) is not str
        or not result["reason"].strip()
        or len(result["reason"].encode()) > 2048
    ):
        raise ValueError("Evaluator output does not contain a strict boolean and bounded reason")
    return result


def inspect_evaluator_environment(output: Path) -> dict:
    """Inspect the approved local image and seccomp state without creating a container."""
    output = private_path(output)
    docker_binary = shutil.which("docker", path=os.defpath)
    if docker_binary is None:
        raise BackendError("MISSING_DOCKER", "Local /usr/bin Docker CLI unavailable")
    config = output / "docker-config"
    config.mkdir(mode=0o700, exist_ok=True)
    docker = [docker_binary, "--config", str(config), "--host", "unix:///var/run/docker.sock"]
    image = inspect_image(docker, IMAGE_REFERENCE, output)
    inspection = run_streamed(
        [*docker, "info", "--format", "{{json .SecurityOptions}}"],
        cwd=output,
        timeout=10,
        max_bytes=STREAM_LIMIT,
    )
    options = json.loads(inspection.stdout)
    if not isinstance(options, list) or "name=seccomp,profile=builtin" not in options:
        raise BackendError("MISSING_SECCOMP", "Docker daemon did not report builtin seccomp")
    return {"docker": docker, "image": image, "seccomp": "name=seccomp,profile=builtin"}


def _create_argv(docker: list[str], image: str, name: str, root: Path, user: str) -> list[str]:
    return [
        *docker,
        "create",
        "--rm",
        "--pull=never",
        "--platform=linux/amd64",
        "--name",
        name,
        "--label",
        f"{LABEL}={name}",
        "--network=none",
        "--ipc=none",
        "--read-only",
        "--cap-drop=ALL",
        "--log-driver=none",
        "--no-healthcheck",
        f"--security-opt={SECURITY_OPT}",
        "--pids-limit=16",
        "--cpus=1",
        "--memory=128m",
        "--memory-swap=128m",
        "--ulimit",
        "fsize=65536:65536",
        "--user",
        user,
        "--mount",
        f"type=bind,src={root},dst=/task,readonly",
        "--workdir",
        "/task",
        "--entrypoint",
        "/usr/bin/env",
        image,
        *CONTAINER_ARGS,
    ]


def _call(docker: list[str], args: list[str], output: Path, timeout: int = 10):
    return run_streamed([*docker, *args], cwd=output, timeout=timeout, max_bytes=STREAM_LIMIT)


def _verify_isolation(config: dict, image: str, name: str, root: Path, user: str) -> dict:
    host = config["HostConfig"]
    expected = {
        "NetworkMode": "none",
        "ReadonlyRootfs": True,
        "Privileged": False,
        "CapDrop": ["ALL"],
        "PidsLimit": 16,
        "Memory": 134217728,
        "MemorySwap": 134217728,
        "NanoCpus": 1000000000,
        "IpcMode": "none",
        "PidMode": "",
        "UTSMode": "",
        "AutoRemove": True,
    }
    settings = config["Config"]
    if (
        any(
            type(host.get(key)) is not type(value) or host[key] != value
            for key, value in expected.items()
        )
        or any(
            host.get(key)
            for key in ("CapAdd", "Devices", "DeviceRequests", "Binds", "Tmpfs", "GroupAdd")
        )
        or host["LogConfig"]["Type"] != "none"
        or host["SecurityOpt"] not in (["no-new-privileges"], [SECURITY_OPT])
        or host.get("Ulimits") != [{"Name": "fsize", "Hard": STREAM_LIMIT, "Soft": STREAM_LIMIT}]
        or config["Image"] != image
        or settings["WorkingDir"] != "/task"
        or settings["Labels"][LABEL] != name
        or settings["User"] != user
        or settings["Entrypoint"] != ["/usr/bin/env"]
        or settings["Cmd"] != CONTAINER_ARGS
    ):
        raise ValueError("The Docker container did not retain the approved isolation settings")
    mounts = config["Mounts"]
    if len(mounts) != 1 or any(
        mounts[0].get(key) != value
        for key, value in {
            "Type": "bind",
            "Source": str(root),
            "Destination": "/task",
            "RW": False,
            "Propagation": "rprivate",
        }.items()
    ):
        raise ValueError("Unexpected Docker mount inventory")
    return {
        **expected,
        "user": user,
        "mounts": mounts,
        "security_opts": host["SecurityOpt"],
        "ulimits": host["Ulimits"],
        "entrypoint": settings["Entrypoint"],
        "command": settings["Cmd"],
    }


def _cleanup(docker: list[str], name: str, output: Path, control: dict) -> None:
    listing = [
        "container",
        "ls",
        "--all",
        "--quiet",
        "--no-trunc",
        "--filter",
        f"label={LABEL}={name}",
    ]
    try:
        ids = _call(docker, listing, output).stdout.splitlines()
        if any(not re.fullmatch(r"[0-9a-f]{64}", container) for container in ids):
            raise ValueError("Unexpected labeled container ID")
        if ids:
            try:
                _call(docker, ["container", "rm", "--force", *ids], output)
            except BackendError as error:
                control["cleanup_warning"] = str(error)
        control["container_absent"] = not _call(docker, listing, output).stdout.strip()
    except (ValueError, BackendError) as error:
        control["cleanup_error"] = str(error)


def _run_control(
    output: Path,
    mount: Path,
    environment: dict,
    expectation: dict,
    user: str,
) -> dict:
    docker, image = environment["docker"], environment["image"]["id"]
    name = f"sna-22652-eval-{uuid.uuid4().hex}"
    argv = _create_argv(docker, image, name, mount, user)
    control = {
        **expectation,
        "docker_create_argv": argv,
        "docker_start_attempted": False,
        "execution_status": "NOT_RUN",
        "container_absent": False,
        "verdict": None,
        "verdict_correct": None,
        "exit_code": None,
    }
    started = time.monotonic()
    try:
        created = run_streamed(argv, cwd=output, timeout=10, max_bytes=STREAM_LIMIT)
        identifier = created.stdout.strip()
        if not re.fullmatch(r"[0-9a-f]{64}", identifier):
            raise ValueError("Docker did not return a full container ID")
        control["container_id"] = identifier
        ret = _call(docker, ["container", "inspect", identifier], output)
        (config,) = json.loads(ret.stdout, object_pairs_hook=unique_object)
        control["isolation"] = _verify_isolation(config, image, name, mount, user)
        start = ["container", "start", "--attach", identifier]
        control["docker_start_argv"] = [*docker, *start]
        control["docker_start_attempted"] = True
        control["execution_status"] = "FAILED"
        result = _call(docker, start, output, timeout=WATCHDOG)
        control["exit_code"] = result.returncode
        for label, stream in (("stdout", result.stdout), ("stderr", result.stderr)):
            log = output / f"{expectation['control']}.{label}.txt"
            log.write_text(stream, encoding="utf-8")
            control[f"{label}_sha256"] = _digest(log.read_bytes())
        if result.returncode != 0:
            raise ValueError("Evaluator container exited unsuccessfully")
        verdict = parse_verdict(result.stdout)
        control["verdict"] = verdict
        control["verdict_correct"] = verdict["valid"] is expectation["expected"]
        control["execution_status"] = "PASS"
    except (BackendError, OSError, ValueError, KeyError, TypeError) as error:
        control["error"] = str(error)
        control["error_category"] = getattr(error, "category", type(error).__name__)
        if control["docker_start_attempted"]:
            control["verdict_correct"] = False
            exit_match = re.match(r"NONZERO_EXIT: rc=(\d+)", str(error))
            if exit_match:
                control["exit_code"] = int(exit_match[1])
    finally:
        _cleanup(docker, name, output, control)
        control["elapsed_seconds"] = round(time.monotonic() - started, 6)
    return control


def _check_controls(controls: Path, reference: bytes) -> tuple[dict, dict]:
    fixtures = _fixtures(reference)
    plan_path = contained(controls, CONTROL_RECEIPT)
    plan = json.loads(plan_path.read_bytes(), object_pairs_hook=unique_object)
    if (
        plan["evidence_type"] != "SYNTHETIC"
        or plan["reference_sha256"] != REFERENCE_SHA256
        or plan["protocol_sha256"] != _digest((PILOT / "protocol.json").read_bytes())
        or plan["oracle_sha256"] != _digest((PILOT / "verify.py").read_bytes())
        or plan["atol"] != 1e-12
        or plan["rtol"] != 1e-12
        or len(plan["controls"]) != len(fixtures)
    ):
        raise ValueError("Invalid evaluator control plan")
    for index, (name, data) in enumerate(fixtures.items()):
        control = plan["controls"][index]
        parent = contained(controls, f"{name}/pred_results")
        if (
            control["control"] != name
            or control["mandatory"] is not (index < 5)
            or control["expected"] is not (name in {"correct", "near"})
            or control["prediction_sha256"] != (_digest(data) if data is not None else None)
        ):
            raise ValueError("Evaluator control expectations changed")
        if data is None:
            if any(parent.iterdir()):
                raise ValueError("Missing-prediction control is not empty")
        elif contained(parent, PREDICTION.name).read_bytes() != data:
            raise ValueError(f"Evaluator control bytes changed: {name}")
    return plan, fixtures


def _materialize(mount: Path, source: bytes, runner: bytes, reference: bytes, data: bytes | None):
    payloads = {"eval_script.py": source, "runner.py": runner, GOLD.as_posix(): reference}
    if data is not None:
        payloads[PREDICTION.as_posix()] = data
    (mount / PREDICTION.parent).mkdir(parents=True)
    for name, payload in payloads.items():
        path = mount / name
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("xb") as stream:
            stream.write(payload)


def validate_evaluator(
    evaluator: Path,
    *,
    evaluator_sha256: str,
    reference: bytes,
    controls: Path,
    output: Path,
) -> dict:
    """Run the frozen evaluator only after authorization has been checked by the caller."""
    output = private_path(output)
    controls = private_path(controls)
    evaluator = private_path(evaluator)
    if output.is_relative_to(controls) or output.is_relative_to(evaluator.parent):
        raise ValueError(
            "Evaluator validation requires a fresh directory separate from its sources"
        )
    output.mkdir(mode=0o700, parents=True, exist_ok=False)
    result = {
        "schema_version": 1,
        "task": TASK,
        "d3_gym_commit": D3_PIN,
        "started_utc": datetime.now(UTC).isoformat(),
        "validation_status": "BLOCKED",
        "evaluator_sha256": evaluator_sha256,
        "reference_sha256": _digest(reference),
        "image_reference": IMAGE_REFERENCE,
        "atol": 1e-12,
        "rtol": 1e-12,
        "evaluator_timeout_seconds": CONTAINER_TIMEOUT,
        "client_timeout_seconds": WATCHDOG,
        "per_stream_limit_bytes": STREAM_LIMIT,
        "controls": [],
        "mandatory_positive_passed": None,
        "mandatory_negative_passed": None,
        "actual_docker_start_attempts": 0,
    }
    try:
        source_info = evaluator.stat()
        if (
            not stat.S_ISREG(source_info.st_mode)
            or source_info.st_size > MAX_SOURCE
            or source_info.st_nlink != 1
        ):
            raise ValueError("Expected a small regular evaluator artifact without links")
        source = evaluator.read_bytes()
        if _digest(source) != evaluator_sha256:
            raise ValueError("Evaluator bytes changed after the generation receipt")
        try:
            check_static_evaluator(source.decode("utf-8"))
        except (ValueError, UnicodeError):
            result["validation_status"] = "STATIC_REJECTED"
            raise
        plan, fixtures = _check_controls(controls, reference)
        result["controls_sha256"] = _digest((controls / CONTROL_RECEIPT).read_bytes())
        if not os.getuid() or not os.getgid():
            raise ValueError("Run the evaluator controls from a non-root WSL account")
        user = f"{os.getuid()}:{os.getgid()}"
        environment = inspect_evaluator_environment(output)
        result["environment"] = environment
        runner = WORKER.read_bytes()
        result["runner_sha256"] = _digest(runner)
        for expectation in plan["controls"]:
            mount = output / "mounts" / uuid.uuid4().hex
            _materialize(mount, source, runner, reference, fixtures[expectation["control"]])
            control = _run_control(output, mount, environment, expectation, user)
            result["controls"].append(control)
            if control["docker_start_attempted"]:
                result["actual_docker_start_attempts"] += 1
            if not control["docker_start_attempted"] or control["container_absent"] is not True:
                break
        mandatory = [case for case in result["controls"] if case["mandatory"]]
        if result["actual_docker_start_attempts"]:
            result["mandatory_positive_passed"] = sum(
                case["expected"] and case["verdict_correct"] is True for case in mandatory
            )
            result["mandatory_negative_passed"] = sum(
                not case["expected"] and case["verdict_correct"] is True for case in mandatory
            )
            result["validation_status"] = "REAL_FAILURE"
            if len(result["controls"]) == len(fixtures) and all(
                case["execution_status"] == "PASS"
                and case["container_absent"] is True
                and case["verdict_correct"] is True
                for case in result["controls"]
            ):
                result["validation_status"] = "PASS"
    except (BackendError, OSError, ValueError, KeyError, TypeError) as error:
        result["failure_reason"] = str(error)
        if result["actual_docker_start_attempts"]:
            result["validation_status"] = "REAL_FAILURE"
    finally:
        write_json(output / "evaluator_validation.json", result)
    return result
