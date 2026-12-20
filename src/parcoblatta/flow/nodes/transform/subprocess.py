from parcoblatta.flow.base_models import ScalarModel
from .base import Transform

class SubprocessTransform(ScalarModel, Transform):
    command: str

