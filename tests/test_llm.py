import time
from datetime import timedelta

import pytest
from pydantic import ValidationError
from pydantic_ai.messages import ModelMessage, ModelResponse, TextPart
from pydantic_ai.models.function import AgentInfo, FunctionModel

from parcoblatta.flow.base import Flow
from parcoblatta.flow.nodes import LlmNode
from parcoblatta.flow.record import Record


def echo(messages: list[ModelMessage], info: AgentInfo) -> ModelResponse:
    """ replies with `instructions|user` so tests can see exactly what was sent """
    parts = [p for m in messages for p in m.parts]
    user = "".join(p.content for p in parts if p.part_kind == "user-prompt")
    return ModelResponse(parts=[TextPart(f"{info.instructions or ''}|{user}")])


def llm(**kw):
    if "model" not in kw.get("spec", {}):
        kw.setdefault("model", "test")
    return LlmNode(**kw)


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
    LlmNode(spec={"model": "anthropic:claude-opus-5-5"}, prompt="{{ content }}")


def test_rejects_bad_template():
    with pytest.raises(ValidationError):
        llm(prompt="{{ unclosed")


def test_model_goes_in_spec():
    t = llm(model="openai:gpt-4o", spec={"instructions": "terse"})
    assert (t.spec.model, t.spec.instructions) == ("openai:gpt-4o", "terse")
    assert LlmNode.model_fields["spec"].default.model is None  # the default spec is not changed


def test_rejects_two_models():
    with pytest.raises(ValidationError, match="once"):
        llm(model="openai:gpt-4o", spec={"model": "openai:gpt-4o-mini"})


@pytest.mark.parametrize("bad", [{}, {"prompt": "hi"}, {"spec": {"instructions": "terse"}}])
def test_requires_a_model(bad):
    with pytest.raises(ValidationError, match="set a model"):
        LlmNode(**bad)


@pytest.mark.parametrize("prompt", ["review {{ content }}", "{{content}}", "review this"])
def test_scalar_prompt_is_explained(prompt):
    with pytest.raises(ValidationError, match="use `prompt:`"):
        LlmNode.model_validate(prompt)


@pytest.mark.parametrize("yaml, expected", [
    ("llm: anthropic:claude-opus-5-5", LlmNode(model="anthropic:claude-opus-5-5")),
    ("llm: {model: 'openai:gpt-4o', prompt: hi}", LlmNode(spec={"model": "openai:gpt-4o"}, model="openai:gpt-4o", prompt="hi")),
    ("llm: {spec: {model: 'anthropic:claude-opus-5-5', instructions: terse}}",
     LlmNode(spec={"model": "anthropic:claude-opus-5-5", "instructions": "terse"})),
])
def test_yaml(yaml, expected):
    flow = Flow.model_validate_yaml(f"source: {{text: x}}\ntransform:\n  - {yaml}\nsink: {{stdout: }}\n")
    assert flow.transform == [expected]


@pytest.fixture
def cache_dir(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path))
    return tmp_path / "parcoblatta" / "llm"


def counted(t, *contents):
    """ `(replies, number of requests)`; reply n of this run is `n:prompt` """
    calls = []

    def model(messages, info):
        calls.append(messages[-1].parts[-1].content)
        return ModelResponse(parts=[TextPart(f"{len(calls)}:{calls[-1]}")])

    with t._agent.override(model=FunctionModel(model)):
        return [r.content for r in t.stream(map(Record, contents))], len(calls)


def test_no_cache_by_default(cache_dir):
    assert [counted(llm(), "x", "x")[1] for _ in range(2)] == [2, 2]
    assert not cache_dir.exists()


def test_cache_is_reused_by_the_next_run(cache_dir):
    assert counted(llm(cache=True), "a", "b") == (["1:a", "2:b"], 2)
    assert counted(llm(cache=True), "b", "new", "a") == (["2:b", "1:new", "1:a"], 1)
    assert len(list(cache_dir.iterdir())) == 3  # no temporary files left


def test_cache_depends_on_spec(cache_dir, monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "unused")  # the agent needs one to load; the model is overridden
    counted(llm(cache=True), "x")
    assert counted(llm(cache=True, spec={"instructions": "terse"}), "x")[1] == 1
    assert counted(llm(cache=True, model="openai:gpt-4o"), "x")[1] == 1


def test_cache_keeps_structured_output(cache_dir):
    file_reply = {"severity": "high"}
    t = llm(cache=True)
    t._agent.run_sync = lambda prompt: type("Result", (), {"output": file_reply})
    assert [r.content for r in t.stream([Record("x")])] == [file_reply]
    assert counted(llm(cache=True), "x") == ([file_reply], 0)


def test_failures_are_not_cached(cache_dir):
    def fail(messages, info):
        raise RuntimeError("down")

    t = llm(cache=True)
    with t._agent.override(model=FunctionModel(fail)), pytest.raises(RuntimeError):
        list(t.stream([Record("x")]))
    assert counted(llm(cache=True), "x") == (["1:x"], 1)


@pytest.fixture
def days_later(monkeypatch):
    start = time.time()
    return lambda days: monkeypatch.setattr(time, "time", lambda: start + days * 86400)


def test_cache_expires_by_creation_not_use(cache_dir, days_later):
    counted(llm(cache=True), "x")
    days_later(29)
    assert counted(llm(cache=True), "x")[1] == 0
    days_later(31)  # the hit on day 29 didn't renew it
    assert counted(llm(cache=True), "x")[1] == 1


def test_cache_expiry(cache_dir, days_later):
    counted(llm(cache={"expiry": "7d"}), "x")
    days_later(6)
    assert counted(llm(cache={"expiry": "7d"}), "x")[1] == 0
    days_later(8)
    assert counted(llm(cache={"expiry": "7d"}), "x")[1] == 1


def test_short_expiry_does_not_delete_longer_lived_replies(cache_dir, days_later):
    counted(llm(cache=True), "long")
    days_later(2)
    assert counted(llm(cache={"expiry": "1d"}), "long", "short")[1] == 2  # too old for this node
    counted(llm(cache=True), "other")
    days_later(4)
    counted(llm(cache={"expiry": "1d"}), "short")
    assert counted(llm(cache=True), "other")[1] == 0


@pytest.mark.parametrize("value, enabled, days", [
    (True, True, 30), (False, False, 30), ({"expiry": "7d"}, True, 7), ({"enabled": False, "expiry": "7d"}, False, 7),
])
def test_cache_config(value, enabled, days):
    cache = llm(cache=value).cache
    assert (cache.enabled, cache.expiry) == (enabled, timedelta(days=days))


@pytest.mark.parametrize("bad", [{"expiry": "0d"}, {"expiry": "soon"}, {"expires": "7d"}])
def test_rejects_bad_cache(bad):
    with pytest.raises(ValidationError):
        llm(cache=bad)
