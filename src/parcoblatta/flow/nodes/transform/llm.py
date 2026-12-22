from .base import Transform

class LlmTransform(Transform):
    prompt: str = ""
    model: str = "gpt-4o"

