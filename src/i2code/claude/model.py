"""The model `i2code --model` tells Claude to use."""

import os
from typing import Optional

MODEL_ENV = "I2CODE_MODEL"


def use_model(model_name: str) -> None:
    os.environ[MODEL_ENV] = model_name


def model() -> Optional[str]:
    return os.environ.get(MODEL_ENV)
