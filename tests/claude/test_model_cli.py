"""Acceptance test for the top-level --model option."""

from unittest.mock import MagicMock, patch

import pytest
from click.testing import CliRunner

from i2code.cli import main


@pytest.mark.unit
class TestModelOption:

    def test_passes_model_to_claude(self, tmp_path, monkeypatch):
        idea_dir = tmp_path / "project" / "docs" / "ideas" / "my-idea"
        idea_dir.mkdir(parents=True)
        (idea_dir / "my-idea-idea.md").write_text("An idea\n")
        monkeypatch.chdir(tmp_path)

        with patch("i2code.implement.claude_runner.subprocess.run") as mock_run:
            mock_run.return_value = MagicMock(returncode=0)
            result = CliRunner().invoke(
                main,
                ["--model", "opus", "spec", "create", str(idea_dir)],
            )

        assert result.exit_code == 0, result.output
        mock_run.assert_called_once()
        argv = mock_run.call_args[0][0]
        assert argv[argv.index("--model") + 1] == "opus"
