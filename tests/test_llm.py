import pytest
from pydantic import ValidationError
from pydantic_ai.messages import ModelMessage, ModelResponse, TextPart
from pydantic_ai.models.function import AgentInfo, FunctionModel

from parcoblatta.flow.base import Flow
from parcoblatta.flow.nodes import LlmTransform
from parcoblatta.flow.record import Record


def echo(messages: list[ModelMessage], info: AgentInfo) -> ModelResponse:
    """ replies with `instructions|user` so tests can see exactly what was sent """
    parts = [p for m in messages for p in m.parts]
    user = "".join(p.content for p in parts if p.part_kind == "user-prompt")
    return ModelResponse(parts=[TextPart(f"{info.instructions or ''}|{user}")])


def llm(**kw):
    return LlmTransform(**kw)


def reply(t, *records):
    with t._agent.override(model=FunctionModel(echo)):  # never call a real provider
        return [(r.content, r.meta) for r in t.stream(records)]


def test_prompt_template_sees_content_and_meta():
    t = llm(prompt="review {{ meta.file }}: {{ content.text }}")
    assert reply(t, Record({"text": "def f(): pass"}, {"file": "x.py"})) == [
        ("|review x.py: def f(): pass", {"file": "x.py"}),
    ]


def test_no_prompt_sends_content():
    assert reply(llm(), Record("hello"), Record({"a": 1})) == [("|hello", {}), ("|{'a': 1}", {})]


def test_each_prompt_is_a_request(tmp_path):
    (tmp_path / "p.j2").write_text("file {{ content }}")
    t = llm(prompt={"text": ["a {{ content }}", "b {{ content }}"], "file": tmp_path / "p.j2"})
    assert reply(t, Record("x", {"n": 1})) == [("|a x", {"n": 1}), ("|b x", {"n": 1}), ("|file x", {"n": 1})]


def test_instructions():
    assert reply(llm(spec={"instructions": "be terse"}, prompt="{{ content }}"), Record("x")) == [("be terse|x", {})]


def test_loads_without_api_key(monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    LlmTransform(spec={"model": "anthropic:claude-opus-5-5"}, prompt="{{ content }}")


def test_rejects_bad_template():
    with pytest.raises(ValidationError):
        LlmTransform(prompt="{{ unclosed")


@pytest.mark.parametrize("yaml, expected", [
    ("llm: 'review {{ content }}'", LlmTransform(prompt="review {{ content }}")),
    ("llm: {spec: {model: 'anthropic:claude-opus-5-5', instructions: terse}}",
     LlmTransform(spec={"model": "anthropic:claude-opus-5-5", "instructions": "terse"})),
])
def test_yaml(yaml, expected):
    flow = Flow.model_validate_yaml(f"source: {{text: x}}\ntransform:\n  - {yaml}\nsink: {{stdout: }}\n")
    assert flow.transform == [expected]
