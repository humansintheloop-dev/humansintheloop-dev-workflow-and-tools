"""Acceptance tests for the top-level --permission-mode option."""

from unittest.mock import MagicMock, patch

import pytest
from click.testing import CliRunner

from i2code.cli import main


def claude_argv_for_spec_create(tmp_path, monkeypatch, *global_options):
    idea_dir = tmp_path / "workspace" / "project" / "docs" / "ideas" / "my-idea"
    idea_dir.mkdir(parents=True)
    (idea_dir / "my-idea-idea.md").write_text("An idea\n")
    (tmp_path / "workspace" / ".erm").mkdir()
    monkeypatch.chdir(tmp_path / "workspace" / "project")

    with patch("i2code.implement.claude_runner.subprocess.run") as mock_run:
        mock_run.return_value = MagicMock(returncode=0)
        result = CliRunner().invoke(
            main, [*global_options, "spec", "create", str(idea_dir)],
        )

    assert result.exit_code == 0, result.output
    mock_run.assert_called_once()
    return mock_run.call_args[0][0]


def permission_mode_values(argv):
    return [argv[i + 1] for i, token in enumerate(argv) if token == "--permission-mode"]


@pytest.mark.unit
class TestPermissionModeOption:

    def test_passes_permission_mode_to_claude(self, tmp_path, monkeypatch):
        argv = claude_argv_for_spec_create(
            tmp_path, monkeypatch, "--permission-mode", "acceptEdits",
        )

        assert permission_mode_values(argv) == ["acceptEdits"]

    def test_permission_mode_overrides_erm_auto_mode(self, tmp_path, monkeypatch):
        argv = claude_argv_for_spec_create(
            tmp_path, monkeypatch, "--erm", "--permission-mode", "plan",
        )

        assert permission_mode_values(argv) == ["plan"]
