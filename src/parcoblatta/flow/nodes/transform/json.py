import json
from typing import Literal

from parcoblatta.flow.base_models import ScalarModel
from .base import Transform


class JsonTransform(ScalarModel, Transform):
    """ `decode` JSON text into data, or `encode` data as JSON text

    Invalid JSON raises `ValueError`. When encoding, values that aren't JSON types
    (e.g. `Path`) become strings.
    """
    mode: Literal["decode", "encode"] = "encode"

    def __call__(self, content):
        yield json.loads(content) if self.mode == "decode" else json.dumps(content, default=str)
