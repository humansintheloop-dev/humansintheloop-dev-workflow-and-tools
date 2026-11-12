"""Unit tests for how the top-level group handles --permission-mode."""

from unittest.mock import patch

import pytest
from click.testing import CliRunner

from i2code.cli import main


def invoke_main(*args):
    with patch("i2code.cli.use_permission_mode") as mock_use_permission_mode:
        result = CliRunner().invoke(main, [*args, "completion", "--help"])
    return result, mock_use_permission_mode


@pytest.mark.unit
class TestMainPermissionModeOption:

    def test_permission_mode_is_used(self):
        result, mock_use_permission_mode = invoke_main("--permission-mode", "plan")

        assert result.exit_code == 0, result.output
        mock_use_permission_mode.assert_called_once_with("plan")

    def test_without_permission_mode_does_not_use_permission_mode(self):
        result, mock_use_permission_mode = invoke_main()

        assert result.exit_code == 0, result.output
        mock_use_permission_mode.assert_not_called()
