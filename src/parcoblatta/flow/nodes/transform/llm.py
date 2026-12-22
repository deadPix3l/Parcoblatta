import logging
from dataclasses import replace
from functools import cached_property

from jinja2 import Environment, StrictUndefined, Template, TemplateError
from pydantic import model_validator
from pydantic_ai import Agent

from parcoblatta.flow.base_models import ScalarModel
from .base import Transform

logger = logging.getLogger(__name__)


class LlmTransform(ScalarModel, Transform):
    """ send each record to `model`; the reply text becomes the content

    `prompt` is a jinja template that sees `content` and `meta` (like `render`); left empty,
    the content is sent as is (non-`str` content as its `str()`). `system` is an optional
    system prompt. `model` is a pydantic-ai `provider:model` name, e.g.
    `anthropic:claude-opus-5-5`, `openai:gpt-4o`, `ollama:llama3`; the provider's
    API key comes from its usual environment variable (`ANTHROPIC_API_KEY`, ...).
    """
    prompt: str = ""
    model: str = "openai:gpt-4o"
    system: str = ""

    @model_validator(mode="after")
    def _compiles(self):
        try:
            self._template
        except TemplateError as e:
            raise ValueError(f"bad prompt template: {e}") from e
        return self

    @cached_property
    def _template(self) -> Template | None:
        return Environment(undefined=StrictUndefined).from_string(self.prompt) if self.prompt else None

    @cached_property
    def _agent(self) -> Agent:
        # provider/API key are checked on the first request, so a flow loads (e.g. --dry-run) without one
        return Agent(self.model, system_prompt=self.system or (), defer_model_check=True)

    def stream(self, records):
        for record in records:
            prompt = (
                self._template.render(content=record.content, meta=record.meta)
                if self._template else str(record.content)
            )
            logger.debug("sending %d chars to %s", len(prompt), self.model)
            output = self._agent.run_sync(prompt).output
            logger.debug("%s replied with %d chars", self.model, len(output))
            yield replace(record, content=output)
