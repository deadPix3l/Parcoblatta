from parcoblatta.flow.base_models import ScalarModel
from .base import Transform

class JqTransform(ScalarModel, Transform):
    filter: str
