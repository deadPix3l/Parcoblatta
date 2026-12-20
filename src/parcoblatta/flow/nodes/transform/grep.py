from parcoblatta.flow.base_models import ScalarModel
from .base import Transform

class GrepTransform(ScalarModel, Transform):
    pattern: str
    flags: str = ""
