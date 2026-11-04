"""Unit tests for how the top-level group handles --model."""

from unittest.mock import patch

import pytest
from click.testing import CliRunner

from i2code.cli import main


def invoke_main(*args):
    with patch("i2code.cli.use_model") as mock_use_model:
        result = CliRunner().invoke(main, [*args, "completion", "--help"])
    return result, mock_use_model


@pytest.mark.unit
class TestMainModelOption:

    def test_model_is_used(self):
        result, mock_use_model = invoke_main("--model", "opus")

        assert result.exit_code == 0, result.output
        mock_use_model.assert_called_once_with("opus")

    def test_without_model_does_not_use_model(self):
        result, mock_use_model = invoke_main()

        assert result.exit_code == 0, result.output
        mock_use_model.assert_not_called()
