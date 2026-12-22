from parcoblatta.flow.base_models import ScalarModel
from .base import Transform

class LlmTransform(ScalarModel, Transform):
    prompt: str = ""
    model: str = "gpt-4o"

