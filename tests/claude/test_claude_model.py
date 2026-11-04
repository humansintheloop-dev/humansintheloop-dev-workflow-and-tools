"""Unit tests for the model `i2code --model` tells Claude to use."""

import pytest

from i2code.claude.model import model, use_model


@pytest.mark.unit
class TestModel:

    def test_no_model_when_model_not_used(self):
        assert model() is None

    def test_returns_model_that_was_used(self):
        use_model("opus")

        assert model() == "opus"
