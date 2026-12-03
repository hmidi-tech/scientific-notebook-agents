"""Offline checks for the distributable D3-Gym integration patch."""

import importlib
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch


ROOT = Path(__file__).resolve().parents[1]
PIN = "5c981359b0e1cde597e7f1142bb8ddc7ea0c3cdb"


class D3GymPackageTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temporary = tempfile.TemporaryDirectory(prefix="d3-gym-package-")
        cls.checkout = Path(cls.temporary.name) / "D3-Gym"
        subprocess.run(
            ["bash", str(ROOT / "scripts/setup_d3_gym_integration.sh"),
             "--source", str(ROOT / "external/D3-Gym"),
             "--destination", str(cls.checkout)],
            check=True, capture_output=True, text=True, timeout=60,
        )
        cls.workflow = cls.checkout / "workflow"
        sys.path.insert(0, str(cls.workflow))
        cls.driver = importlib.import_module("run_d3_creation_workflow")
        cls.filter = importlib.import_module("filter_tasks")
        cls.engine_module = importlib.import_module("engine.base_engine")
        cls.claude_module = importlib.import_module("engine.claude_cli_engine")

    @classmethod
    def tearDownClass(cls):
        sys.path.remove(str(cls.workflow))
        for name in ("run_d3_creation_workflow", "filter_tasks", "engine.base_engine",
                     "engine.claude_cli_engine", "engine.codex_cli_engine", "engine",
                     "judge_results", "generate_eval_scripts", "utils",
                     "utils.cost_tracking", "utils.file_utils"):
            sys.modules.pop(name, None)
        cls.temporary.cleanup()

    def test_setup_is_pinned_and_does_not_replace_destination(self):
        head = subprocess.run(
            ["git", "-C", str(self.checkout), "rev-parse", "HEAD"],
            check=True, capture_output=True, text=True,
        ).stdout.strip()
        self.assertEqual(head, PIN)
        again = subprocess.run(
            ["bash", str(ROOT / "scripts/setup_d3_gym_integration.sh"),
             "--source", str(ROOT / "external/D3-Gym"),
             "--destination", str(self.checkout)],
            capture_output=True, text=True, timeout=10,
        )
        self.assertNotEqual(again.returncode, 0)
        self.assertIn("already exists", again.stderr)

    def test_patched_workflow_has_valid_python_syntax(self):
        for source in self.workflow.rglob("*.py"):
            compile(source.read_bytes(), str(source), "exec")

    def test_claude_backend_routes_explicit_model_and_inherits_provider_names(self):
        response = subprocess.CompletedProcess(
            [], 0, json.dumps({"result": "SYNTHETIC_OK", "usage": {
                "input_tokens": 3, "output_tokens": 2}, "subtype": "success"}), "",
        )
        with patch.object(self.claude_module.subprocess, "run", return_value=response) as run:
            with patch.dict(os.environ, {"ANTHROPIC_AUTH_TOKEN": "SYNTHETIC",
                                      "ANTHROPIC_BASE_URL": "https://example.invalid"}):
                result = self.engine_module.LLMEngine("claude_cli:glm-5.3").respond(
                    [{"role": "user", "content": "SYNTHETIC prompt"}], 0.1,
                )
        self.assertEqual(result, ("SYNTHETIC_OK", 3, 2, "success"))
        command = run.call_args.args[0]
        self.assertEqual(command[command.index("--model") + 1], "glm-5.3")
        self.assertEqual(run.call_args.kwargs["env"]["ANTHROPIC_AUTH_TOKEN"], "SYNTHETIC")

    def test_codex_backend_remains_available(self):
        codex = importlib.import_module("engine.codex_cli_engine")
        response = subprocess.CompletedProcess([], 0, "SYNTHETIC_OK\n", "")
        with patch.object(codex.subprocess, "run", return_value=response) as run:
            result = self.engine_module.LLMEngine("codex_cli").respond("SYNTHETIC", 0.1)
        self.assertEqual(result, ("SYNTHETIC_OK", None, None, None))
        self.assertEqual(run.call_args.args[0][:2], ["codex", "exec"])

    def test_driver_routes_model_through_all_model_stages(self):
        with tempfile.TemporaryDirectory() as directory:
            argv = ["workflow", "--input-dir", directory, "--output-dir", directory,
                    "--filter-backend", "claude_cli", "--filter-model", "qwen3.7-plus",
                    "--judge-engine", "claude_cli:qwen3.7-plus",
                    "--eval-engine", "claude_cli:qwen3.7-plus"]
            with patch.object(sys, "argv", argv), patch.object(self.driver, "run_step", return_value=True) as run:
                self.driver.main()
        commands = [call.args[1] for call in run.call_args_list]
        self.assertEqual(len(commands), 4)
        self.assertEqual(commands[0][commands[0].index("--model") + 1], "qwen3.7-plus")
        self.assertEqual(commands[2][commands[2].index("--llm-engine") + 1],
                         "claude_cli:qwen3.7-plus")
        self.assertEqual(commands[3][commands[3].index("--llm-engine-name") + 1],
                         "claude_cli:qwen3.7-plus")

    def test_filter_enumerates_multiple_synthetic_tasks(self):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            inputs, output = base / "inputs", base / "output"
            for name in ("task_synthetic_a", "task_synthetic_b"):
                task = inputs / name
                task.mkdir(parents=True)
                (task / "gold_program.py").write_text("# SYNTHETIC\n")
            argv = ["filter_tasks", "--input-dir", str(inputs), "--output-dir", str(output),
                    "--backend", "claude_cli", "--model", "glm-5.3", "--max-workers", "2"]
            verdict = "#### dummy_data: 0\n#### has_mock: 0\n#### valid: 1\n#### response: SYNTHETIC\n"
            with patch.object(sys, "argv", argv), patch.object(
                self.filter, "call_claude_headless", return_value=verdict,
            ) as cli:
                self.filter.main()
            self.assertEqual(cli.call_count, 2)
            self.assertEqual({p.name for p in output.iterdir() if p.is_dir()},
                             {"logs", "task_synthetic_a", "task_synthetic_b"})
            summary = next((output / "logs").glob("filter_results_*.json"))
            self.assertEqual(json.loads(summary.read_text())["total_tasks"], 2)

    def test_synthetic_judge_and_generator_use_cli_engine_contract(self):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            task = base / "input/task_synthetic"
            (task / "pred_results").mkdir(parents=True)
            gold = task / "benchmark/eval_programs/gold_results"
            gold.mkdir(parents=True)
            (task / "task_instruction.txt").write_text("SYNTHETIC: produce output.csv\n")
            (task / "pred_results/output.csv").write_text("value\n1\n")
            (gold / "output.csv").write_text("value\n1\n")

            judge = importlib.import_module("judge_results")
            judge._cost_tracker = Mock()
            fake_engine = Mock()
            fake_engine.respond.return_value = (
                '{"valid": true, "reason": "SYNTHETIC", "confidence": 1.0}', 4, 3, "success",
            )
            verdict = judge.evaluate_task(task, fake_engine)
            self.assertTrue(verdict["valid"])
            self.assertEqual(fake_engine.respond.call_count, 1)

            previous = Path.cwd()
            try:
                os.chdir(base)
                generator = importlib.import_module("generate_eval_scripts")
                generator._cost_tracker = Mock()
                fake_engine.respond.side_effect = [
                    ("SYNTHETIC plan", 4, 3, "success"),
                    ("def eval():\n    return True, 'SYNTHETIC'\n", 4, 3, "success"),
                ]
                with patch.object(generator, "LLMEngine", return_value=fake_engine):
                    result = generator.process_task(task, base / "output", "claude_cli:glm-5.3")
            finally:
                os.chdir(previous)
            self.assertTrue(result["success"], result["error"])
            script = base / "output/task_synthetic/eval_script.py"
            self.assertIn("SYNTHETIC", script.read_text())
            compile(script.read_bytes(), str(script), "exec")
            self.assertEqual(fake_engine.respond.call_count, 3)


if __name__ == "__main__":
    unittest.main()
