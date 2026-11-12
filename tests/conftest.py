"""Fixtures shared by every test."""

import pytest

from i2code.claude.added_dirs import ADDED_DIRS_ENV
from i2code.claude.erm import ERM_ROOT_ENV
from i2code.claude.model import MODEL_ENV
from i2code.claude.permission_mode import PERMISSION_MODE_ENV


@pytest.fixture(autouse=True)
def without_erm_root(monkeypatch):
    """Clear the ERM root so neither the shell nor `i2code --erm` leaks into a test."""
    monkeypatch.setenv(ERM_ROOT_ENV, "placeholder")
    monkeypatch.delenv(ERM_ROOT_ENV)


@pytest.fixture(autouse=True)
def without_added_dirs(monkeypatch):
    """Clear the added directories so neither the shell nor `i2code --add-dir` leaks into a test."""
    monkeypatch.setenv(ADDED_DIRS_ENV, "placeholder")
    monkeypatch.delenv(ADDED_DIRS_ENV)


@pytest.fixture(autouse=True)
def without_model(monkeypatch):
    """Clear the model so neither the shell nor `i2code --model` leaks into a test."""
    monkeypatch.setenv(MODEL_ENV, "placeholder")
    monkeypatch.delenv(MODEL_ENV)


@pytest.fixture(autouse=True)
def without_permission_mode(monkeypatch):
    """Clear the permission mode so neither the shell nor `i2code --permission-mode` leaks into a test."""
    monkeypatch.setenv(PERMISSION_MODE_ENV, "placeholder")
    monkeypatch.delenv(PERMISSION_MODE_ENV)
