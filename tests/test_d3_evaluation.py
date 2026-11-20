import json
import os
import signal
import sys

import pytest
from support.docker_fixture import FixtureDocker

from scientific_notebook_agents.agents.process import BackendError, run_streamed
from scientific_notebook_agents.d3.evaluator import (
    EvaluationConfig,
    evaluate_submission,
    parse_verdict,
)
from scientific_notebook_agents.d3.isolation import export_solver_inputs
from scientific_notebook_agents.d3.submission import (
    freeze_submission,
    solver_container_plan,
    verify_submission,
)
from scientific_notebook_agents.safety import PROJECT_ROOT, SafetyError

IMAGE = "hananemoussa/d3-gym@sha256:" + "a" * 64


@pytest.fixture
def submission(tmp_path):
    solution = tmp_path / "authored/solution.py"
    solution.parent.mkdir()
    solution.write_text("# SYNTHETIC frozen submission")
    predictions = tmp_path / "predicted"
    predictions.mkdir()
    (predictions / "summary.json").write_text('{"mean":5.0,"n":4}')
    bundle = tmp_path / "sealed"
    freeze_submission(solution, predictions, bundle)
    return bundle


def config(**kwargs):
    return EvaluationConfig(
        task_id="task_synthetic_mean",
        image=IMAGE,
        evidence_type="SYNTHETIC",
        provenance_url="synthetic://authored",
        **kwargs,
    )


def daemon(fixture_root, **kwargs):
    return FixtureDocker(fixture_root / "d3/task_synthetic_mean/private/expected.json", **kwargs)


def test_complete_private_evaluation_process(submission, tmp_path, fixture_root):
    boundary = daemon(fixture_root)
    result = evaluate_submission(
        submission,
        tmp_path / "private-evaluation",
        config(verdict_contract="json_v1"),
        approved=True,
        command=boundary,
    )
    assert result["validation_status"] == "TESTED_SYNTHETIC"
    assert result["evaluation_pass"] is True
    assert boundary.evaluator_pid and boundary.removed
    create = next(cmd for cmd in boundary.calls if cmd[1] == "create")
    assert str(submission / "solution.py") not in " ".join(create)
    assert "--network=none" in create and "--read-only" in create
    assert "--log-opt=max-file=1" in create and "--log-opt=compress=false" in create
    assert "readonly" in create[create.index("--mount") + 1]
    assert (tmp_path / "private-evaluation/evaluator.stdout.txt").exists()
    assert json.loads((tmp_path / "private-evaluation/evaluation.json").read_text()) == result


def test_exit_zero_is_not_an_evaluation_pass(submission, tmp_path, fixture_root):
    result = evaluate_submission(
        submission, tmp_path / "evaluation", config(), approved=True, command=daemon(fixture_root)
    )
    assert result["evaluation_pass"] is None
    assert result["verdict_status"] == "BLOCKED_UNVERIFIED_FORMAT"
    assert result["container_state"]["ExitCode"] == 0


@pytest.mark.parametrize(
    "fault,category",
    [
        ({"fail_command": "wait"}, "TIMEOUT"),
        ({"logs_override": "False rejected"}, "INVALID_RESPONSE"),
        ({"state_exit": 7}, "EVALUATOR_EXIT"),
        ({"state_exit": 137, "oom": True}, "OOM_KILLED"),
        ({"malformed_image": True}, "INVALID_RESPONSE"),
    ],
)
def test_failure_reporting_and_cleanup(submission, tmp_path, fixture_root, fault, category):
    boundary = daemon(fixture_root, **fault)
    result = evaluate_submission(
        submission,
        tmp_path / "evaluation",
        config(verdict_contract="json_v1"),
        approved=True,
        command=boundary,
    )
    assert result["validation_status"] == "BLOCKED"
    assert result["error_category"] == category
    assert result["evaluation_pass"] is None
    if not fault.get("malformed_image"):
        assert boundary.removed and result["cleanup_status"] == "REMOVED"
        assert (tmp_path / "evaluation/evaluator.stdout.txt").exists()


def test_cleanup_never_removes_an_unowned_container(submission, tmp_path, fixture_root):
    boundary = daemon(fixture_root, bad_owner=True)
    result = evaluate_submission(
        submission, tmp_path / "evaluation", config(), approved=True, command=boundary
    )
    assert not boundary.removed
    assert result["cleanup_status"] == result["validation_status"] == "BLOCKED"


def test_missing_docker_and_approval(submission, tmp_path, monkeypatch):
    monkeypatch.setattr("shutil.which", lambda _: None)
    result = evaluate_submission(submission, tmp_path / "unapproved", config())
    assert result["error_category"] == "APPROVAL_REQUIRED"
    assert not result["commands"]
    result = evaluate_submission(submission, tmp_path / "missing", config(), approved=True)
    assert result["error_category"] == "MISSING_CLI"


def test_synthetic_transport_cannot_claim_real(submission, tmp_path, fixture_root):
    real = EvaluationConfig("task_1", IMAGE, "REAL", "https://example.org/reviewed-task")
    with pytest.raises(SafetyError, match="TESTED_REAL"):
        evaluate_submission(submission, tmp_path / "evaluation", real, command=daemon(fixture_root))


@pytest.mark.parametrize(
    "malformed",
    ["{}", '{"passed":"false","reason":"x"}', '{"passed":true,"reason":3}', "True accepted"],
)
def test_malformed_verdicts_never_pass(malformed):
    with pytest.raises(ValueError):
        parse_verdict(malformed)


def test_frozen_mutation_and_symlink_rejected(submission, tmp_path):
    (submission / "pred_results/summary.json").write_text('{"mean":99.0,"n":4}')
    with pytest.raises(SafetyError, match="SUBMISSION_CHANGED"):
        verify_submission(submission)
    with pytest.raises(SafetyError):
        evaluate_submission(submission, tmp_path / "evaluation", config())


def test_solver_plan_has_only_public_inputs(task, tmp_path):
    public = tmp_path / "public"
    export_solver_inputs(task / "manifest.json", public)
    plan = solver_container_plan(
        public, image="reviewed/solver@sha256:" + "b" * 64, image_review_sha256="c" * 64
    )
    encoded = json.dumps(plan)
    assert str(task) not in encoded
    assert "eval_script.py" not in encoded and "gold_program.py" not in encoded
    assert "private/expected.json" not in encoded
    assert plan["execution_status"] == "NOT_RUN"
    assert sum("type=bind" in arg for arg in plan["create_argv"]) == 1
    with pytest.raises(SafetyError):
        solver_container_plan(public, image=IMAGE, image_review_sha256="c" * 64)


def test_no_gold_artifact_link_in_submission(submission):
    target = PROJECT_ROOT / "tests/fixtures/d3/task_synthetic_mean/private/expected.json"
    (submission / "pred_results/linked.json").symlink_to(target)
    with pytest.raises(SafetyError, match="Symlinks"):
        verify_submission(submission)


def test_streamed_output_budget_and_missing_process(tmp_path):
    with pytest.raises(BackendError, match="OUTPUT_LIMIT"):
        run_streamed(
            [sys.executable, "-c", "import sys; sys.stdout.write('x'*100000)"],
            cwd=tmp_path,
            timeout=10,
            max_bytes=100,
        )
    with pytest.raises(BackendError, match="MISSING_CLI"):
        run_streamed(["sna-nonexistent-fixture-command"], cwd=tmp_path, timeout=10)


@pytest.mark.parametrize("mean,accepted", [(5.0 + 1e-10, True), (5.1, False)])
def test_numeric_decision_in_separate_evaluator(submission, tmp_path, fixture_root, mean, accepted):
    # Re-freeze explicitly modified predictions; the old receipt must never be reused.
    source = tmp_path / "new-predictions"
    source.mkdir()
    (source / "summary.json").write_text(json.dumps({"mean": mean, "n": 4}))
    bundle = tmp_path / "new-sealed"
    freeze_submission(submission / "solution.py", source, bundle)
    result = evaluate_submission(
        bundle,
        tmp_path / "evaluation",
        config(verdict_contract="json_v1"),
        approved=True,
        command=daemon(fixture_root),
    )
    assert result["evaluation_pass"] is accepted
    assert result["validation_status"] == "TESTED_SYNTHETIC"


def test_streamed_timeout_bad_utf8_and_nonzero(tmp_path):
    cases = [
        ("import time; time.sleep(60)", 0.3, "TIMEOUT"),
        ("import os; os.write(1,bytes([255]))", 10, "BAD_UTF8"),
        ("import sys; sys.exit(9)", 10, "NONZERO_EXIT"),
    ]
    for code, timeout, category in cases:
        with pytest.raises(BackendError) as caught:
            run_streamed([sys.executable, "-c", code], cwd=tmp_path, timeout=timeout)
        assert caught.value.category == category


def test_streamed_cleanup_reaches_descendants_after_parent_exits(tmp_path, monkeypatch):
    calls = []
    original = os.killpg

    def tracked(group, sig):
        calls.append(sig)
        return original(group, sig)

    monkeypatch.setattr(os, "killpg", tracked)
    code = (
        "import subprocess,sys; "
        "subprocess.Popen([sys.executable,'-c','import time; time.sleep(60)'])"
    )
    with pytest.raises(BackendError, match="TIMEOUT"):
        run_streamed([sys.executable, "-c", code], cwd=tmp_path, timeout=0.5)
    assert signal.SIGKILL in calls


def test_private_evaluation_cannot_write_into_solver_inputs(
    submission, task, tmp_path, fixture_root
):
    public = tmp_path / "public"
    export_solver_inputs(task / "manifest.json", public)
    with pytest.raises(SafetyError, match="outside the solver inputs"):
        evaluate_submission(
            submission,
            public / "leaked-evaluation",
            config(),
            approved=True,
            command=daemon(fixture_root),
            solver_inputs=public,
        )
    assert not (public / "leaked-evaluation").exists()


def test_real_evaluation_needs_the_explicit_solver_boundary(submission, tmp_path):
    real = EvaluationConfig("task_1", IMAGE, "REAL", "https://example.org/task-provenance")
    with pytest.raises(SafetyError, match="terminated solver session"):
        evaluate_submission(submission, tmp_path / "evaluation", real)
