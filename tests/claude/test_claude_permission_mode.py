"""Unit tests for the permission mode `i2code --permission-mode` tells Claude to use."""

import pytest

from i2code.claude.permission_mode import permission_mode, use_permission_mode


@pytest.mark.unit
class TestPermissionMode:

    def test_no_permission_mode_when_permission_mode_not_used(self):
        assert permission_mode() is None

    def test_returns_permission_mode_that_was_used(self):
        use_permission_mode("plan")

        assert permission_mode() == "plan"
