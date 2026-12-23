"""Regression checks for permission boundaries and daily analysis output."""

import os
from pathlib import Path
import re
import subprocess

import pytest
import yaml


WORKFLOWS = Path(__file__).resolve().parents[1] / ".github" / "workflows"


def jobs(name):
    return yaml.safe_load((WORKFLOWS / name).read_text(encoding="utf-8"))["jobs"]


def test_actions_are_pinned_and_checkout_does_not_persist_pr_credentials():
    for path in WORKFLOWS.glob("*.yml"):
        for job in jobs(path.name).values():
            for step in job.get("steps", []):
                action = step.get("uses")
                if action:
                    assert re.fullmatch(r"[^@]+@[0-9a-f]{40}", action), path
                if action and action.startswith("actions/checkout@") and path.name != "auto-tag.yml":
                    assert step["with"]["persist-credentials"] is False, path


def test_pr_checks_are_read_only_and_review_never_checks_out_pr_code():
    ci = (WORKFLOWS / "ci.yml").read_text(encoding="utf-8")
    assert "pull_request_target" not in ci
    assert "secrets." not in ci and ": write" not in ci
    review = jobs("pr-review.yml")
    assert set(review) == {"review", "comment", "labeler"}
    assert review["review"]["permissions"] == {"contents": "read", "pull-requests": "read"}
    for name, job in review.items():
        for step in job["steps"]:
            if name != "review":
                assert step["uses"].startswith("actions/github-script@")
                assert "secrets." not in str(step)
            if step.get("uses", "").startswith("actions/checkout@"):
                assert step["with"]["ref"] == "${{ github.sha }}"
                assert step["with"]["sparse-checkout"] == ".github/scripts"
            if "secrets." in str(step):
                assert step["if"] == "steps.scope.outputs.status == 'eligible'"
                assert step["run"] == "python -I .github/scripts/ai_review.py"


def test_daily_artifacts_are_private_reports_only():
    steps = jobs("daily_analysis.yml")["analyze"]["steps"]
    uploads = [step for step in steps if step.get("uses", "").startswith("actions/upload-artifact@")]
    assert len(uploads) == 1
    assert uploads[0]["if"] == "success() && github.event.repository.private == true"
    assert uploads[0]["with"]["path"] == "reports/**/*.md"
    assert uploads[0]["with"]["retention-days"] <= 7


@pytest.mark.skipif(os.name != "posix", reason="Daily analysis runs on Ubuntu")
@pytest.mark.parametrize(("mode", "force", "expected", "status"), [
    ("full", "false", "", 0),
    ("market-only", "true", "--market-review --force-run", 0),
    ("stocks-only", "false", "--no-market-review", 7),
])
def test_daily_analysis_keeps_private_output_and_cleans_config(tmp_path, mode, force, expected, status):
    steps = jobs("daily_analysis.yml")["analyze"]["steps"]
    step = next(item for item in steps if item.get("name") == "执行股票分析")
    assert step["env"]["LITELLM_CONFIG_YAML"] == "${{ secrets.LITELLM_CONFIG_YAML }}"
    for name, value in step["env"].items():
        if name.endswith("_EXTRA_HEADERS"):
            assert "vars." not in value and "secrets." in value
    (tmp_path / "main.py").write_text(
        "import os, pathlib, sys\n"
        "config = pathlib.Path(os.environ['LITELLM_CONFIG'])\n"
        "assert config.parent == pathlib.Path(os.environ['RUNNER_TEMP'])\n"
        "assert config.stat().st_mode & 0o077 == 0\n"
        "assert 'LITELLM_CONFIG_YAML' not in os.environ\n"
        "assert config.read_text().strip() == 'private-marker'\n"
        "print(config.read_text())\n"
        "print('private-marker', file=sys.stderr)\n"
        "pathlib.Path('args').write_text(' '.join(sys.argv[1:]))\n"
        "sys.exit(int(os.environ['TEST_EXIT']))\n",
        encoding="utf-8",
    )
    result = subprocess.run(
        ["bash", "-c", step["run"]], cwd=tmp_path, capture_output=True, text=True,
        env={"PATH": os.environ["PATH"], "RUNNER_TEMP": str(tmp_path),
             "LITELLM_CONFIG": "main.py", "LITELLM_CONFIG_YAML": "private-marker",
             "ANALYSIS_MODE": mode, "FORCE_ANALYSIS": force, "TEST_EXIT": str(status)},
        timeout=15,
    )
    assert result.returncode == status
    assert (tmp_path / "args").read_text() == expected
    assert "private-marker" not in result.stdout + result.stderr
    assert not list(tmp_path.glob("litellm.*.yaml"))
