"""The permission mode `i2code --permission-mode` tells Claude to use."""

import os
from typing import Optional

PERMISSION_MODE_ENV = "I2CODE_PERMISSION_MODE"


def use_permission_mode(mode: str) -> None:
    os.environ[PERMISSION_MODE_ENV] = mode


def permission_mode() -> Optional[str]:
    return os.environ.get(PERMISSION_MODE_ENV)
