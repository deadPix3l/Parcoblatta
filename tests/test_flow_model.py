from pathlib import Path
import pytest
import yaml

from pydantic import ValidationError

from parcoblatta.flow.base import Flow
from parcoblatta.flow.nodes import (
    Source, Transform, Sink,
    FileSource, TextSource, StdinSource,
    GithubSource, HttpSource, KafkaSource,
    FileSink, StdoutSink, KafkaSink,
    TreeSitterTransform, LlmTransform, JqTransform, GrepTransform, SubprocessTransform,
    BatchTransform, WindowTransform, LinesTransform, RenderTransform,
)


# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------

def parse(text: str) -> Flow:
    return Flow.model_validate(yaml.safe_load(text))


# ---------------------------------------------------------------------------
# source — dict form
# ---------------------------------------------------------------------------

def test_source_dict_scalar_file():
    f = parse("source:\n  file: src/**/*.py\nsink:\n  stdout:\n")
    assert f.source == [FileSource(type="file", path=[Path("src/**/*.py")])]


def test_source_dict_nested_kafka():
    f = parse("source:\n  kafka:\n    topic: my-topic\nsink:\n  stdout:\n")
    assert f.source == [KafkaSource(type="kafka", topic="my-topic")]


def test_source_dict_null_stdin():
    f = parse("source:\n  stdin:\nsink:\n  stdout:\n")
    assert f.source == [StdinSource()]


def test_source_dict_multiple():
    f = parse("source:\n  file: foo.txt\n  stdin:\nsink:\n  stdout:\n")
    assert len(f.source) == 2
    assert isinstance(f.source[0], FileSource)
    assert isinstance(f.source[1], StdinSource)


def test_source_dict_scalar_github():
    f = parse("source:\n  github: owner/repo\nsink:\n  stdout:\n")
    assert isinstance(f.source[0], GithubSource)
    assert f.source[0].repo == ["owner/repo"]


def test_source_dict_scalar_http():
    f = parse("source:\n  http: https://example.com\nsink:\n  stdout:\n")
    assert isinstance(f.source[0], HttpSource)
    assert f.source[0].url == ["https://example.com"]


def test_source_dict_scalar_text():
    f = parse("source:\n  text: hello world\nsink:\n  stdout:\n")
    assert isinstance(f.source[0], TextSource)
    assert f.source[0].content == ["hello world"]


# ---------------------------------------------------------------------------
# source — list form
# ---------------------------------------------------------------------------

def test_source_list_scalar():
    f = parse("source:\n  - file: foo.txt\nsink:\n  stdout:\n")
    assert isinstance(f.source[0], FileSource)
    assert f.source[0].path == [Path("foo.txt")]


def test_source_list_nested():
    f = parse("source:\n  - file:\n      path: foo.txt\nsink:\n  stdout:\n")
    assert isinstance(f.source[0], FileSource)
    assert f.source[0].path == [Path("foo.txt")]


def test_source_list_null():
    f = parse("source:\n  - stdin:\nsink:\n  stdout:\n")
    assert isinstance(f.source[0], StdinSource)


def test_source_list_multiple():
    f = parse("source:\n  - file: a.py\n  - stdin:\nsink:\n  stdout:\n")
    assert isinstance(f.source[0], FileSource)
    assert isinstance(f.source[1], StdinSource)


# ---------------------------------------------------------------------------
# source — direct model instantiation
# ---------------------------------------------------------------------------

def test_filesource_direct_scalar_string():
    s = FileSource.model_validate("foo.py")
    assert s.path == [Path("foo.py")]


def test_filesource_direct_scalar_path():
    s = FileSource.model_validate(Path("foo.py"))
    assert s.path == [Path("foo.py")]


def test_textsource_direct_scalar():
    s = TextSource.model_validate("hello")
    assert s.content == ["hello"]


def test_githubsource_direct_scalar():
    s = GithubSource.model_validate("owner/repo")
    assert s.repo == ["owner/repo"]


def test_httpsource_direct_scalar():
    s = HttpSource.model_validate("https://example.com")
    assert s.url == ["https://example.com"]


# ---------------------------------------------------------------------------
# source — unknown type raises
# ---------------------------------------------------------------------------

def test_source_unknown_type_raises():
    with pytest.raises(ValidationError):
        parse("source:\n  bogus: value\nsink:\n  stdout:\n")


# ---------------------------------------------------------------------------
# sink — dict form
# ---------------------------------------------------------------------------

def test_sink_dict_null_stdout():
    f = parse("source:\n  stdin:\nsink:\n  stdout:\n")
    assert f.sink == [StdoutSink()]


def test_sink_dict_scalar_file():
    f = parse("source:\n  stdin:\nsink:\n  file: out.txt\n")
    assert isinstance(f.sink[0], FileSink)
    assert f.sink[0].path == [Path("out.txt")]


def test_sink_dict_nested_kafka():
    f = parse("source:\n  stdin:\nsink:\n  kafka:\n    topic: out-topic\n")
    assert isinstance(f.sink[0], KafkaSink)
    assert f.sink[0].topic == ["out-topic"]


def test_sink_list_scalar():
    f = parse("source:\n  stdin:\nsink:\n  - file: out.txt\n")
    assert isinstance(f.sink[0], FileSink)


def test_sink_list_null():
    f = parse("source:\n  stdin:\nsink:\n  - stdout:\n")
    assert isinstance(f.sink[0], StdoutSink)


# ---------------------------------------------------------------------------
# sink — direct model instantiation
# ---------------------------------------------------------------------------

def test_filesink_direct_scalar_string():
    s = FileSink.model_validate("out.txt")
    assert s.path == [Path("out.txt")]


def test_filesink_direct_scalar_path():
    s = FileSink.model_validate(Path("out.txt"))
    assert s.path == [Path("out.txt")]


# ---------------------------------------------------------------------------
# defaults
# ---------------------------------------------------------------------------

def test_kafka_source_default_bootstrap_servers():
    s = KafkaSource.model_validate({"topic": "t"})
    assert s.bootstrap_servers == ["kafka:9092"]


def test_kafka_sink_default_bootstrap_servers():
    s = KafkaSink.model_validate({"topic": "t"})
    assert s.bootstrap_servers == ["kafka:9092"]
    assert s.client_id == "parcoblatta"


def test_github_source_default_host():
    s = GithubSource.model_validate("owner/repo")
    assert s.host == "https://github.com/"
    assert s.branch == ""


def test_http_source_defaults():
    s = HttpSource.model_validate("https://example.com")
    assert s.method == "GET"


# ---------------------------------------------------------------------------
# transform — dict form
# ---------------------------------------------------------------------------

def test_transform_dict_nested_treesitter():
    f = parse("source:\n  stdin:\ntransform:\n  treesitter:\n    language: python\n    query: '(function_definition) @f'\nsink:\n  stdout:\n")
    assert isinstance(f.transform[0], TreeSitterTransform)
    assert f.transform[0].query == ["(function_definition) @f"]


def test_transform_dict_nested_llm():
    f = parse("source:\n  stdin:\ntransform:\n  llm:\n    model: gpt-4o\n    prompt: review this\nsink:\n  stdout:\n")
    assert isinstance(f.transform[0], LlmTransform)
    assert f.transform[0].model == "gpt-4o"
    assert f.transform[0].prompt == "review this"


def test_transform_dict_multiple():
    f = parse("source:\n  stdin:\ntransform:\n  treesitter:\n    query: '(identifier) @x'\n  llm:\n    prompt: review\nsink:\n  stdout:\n")
    assert len(f.transform) == 2
    assert isinstance(f.transform[0], TreeSitterTransform)
    assert isinstance(f.transform[1], LlmTransform)


# ---------------------------------------------------------------------------
# transform — list form
# ---------------------------------------------------------------------------

def test_transform_list_nested():
    f = parse("source:\n  stdin:\ntransform:\n  - treesitter:\n      query: '(identifier) @x'\nsink:\n  stdout:\n")
    assert isinstance(f.transform[0], TreeSitterTransform)


def test_transform_list_multiple():
    f = parse("source:\n  stdin:\ntransform:\n  - treesitter:\n      query: '(identifier) @x'\n  - llm:\n      prompt: review\nsink:\n  stdout:\n")
    assert isinstance(f.transform[0], TreeSitterTransform)
    assert isinstance(f.transform[1], LlmTransform)


# ---------------------------------------------------------------------------
# transform — scalar coercion
# ---------------------------------------------------------------------------

def test_transform_scalar_jq():
    f = parse("source:\n  stdin:\ntransform:\n  jq: '.[] | select(.type)'\nsink:\n  stdout:\n")
    assert isinstance(f.transform[0], JqTransform)
    assert f.transform[0].filter.program_string == ".[] | select(.type)"


def test_transform_scalar_grep():
    f = parse("source:\n  stdin:\ntransform:\n  grep: TODO\nsink:\n  stdout:\n")
    assert isinstance(f.transform[0], GrepTransform)
    assert f.transform[0].pattern == "TODO"


def test_transform_scalar_subprocess():
    f = parse("source:\n  stdin:\ntransform:\n  subprocess: 'cat {}'\nsink:\n  stdout:\n")
    assert isinstance(f.transform[0], SubprocessTransform)
    assert f.transform[0].command == "cat {}"


def test_transform_scalar_llm():
    f = parse("source:\n  stdin:\ntransform:\n  llm: review this\nsink:\n  stdout:\n")
    assert isinstance(f.transform[0], LlmTransform)
    assert f.transform[0].prompt == "review this"


# ---------------------------------------------------------------------------
# transform — direct model instantiation
# ---------------------------------------------------------------------------

def test_jqtransform_direct_scalar():
    t = JqTransform.model_validate(".[]")
    assert t.filter.program_string == ".[]"


def test_greptransform_direct_scalar():
    t = GrepTransform.model_validate("TODO")
    assert t.pattern == "TODO"


def test_subprocesstransform_direct_scalar():
    t = SubprocessTransform.model_validate("cat {}")
    assert t.command == "cat {}"


# ---------------------------------------------------------------------------
# transform — defaults
# ---------------------------------------------------------------------------

def test_treesitter_query_auto_list():
    t = TreeSitterTransform.model_validate({"query": "(identifier) @x"})
    assert t.query == ["(identifier) @x"]


def test_llm_default_model():
    t = LlmTransform.model_validate({"prompt": "review"})
    assert t.model == "openai:gpt-4o"


def test_grep_default_flags():
    t = GrepTransform.model_validate("TODO")
    assert t.flags == ""


# ---------------------------------------------------------------------------
# transform — unknown type raises
# ---------------------------------------------------------------------------

def test_transform_unknown_type_raises():
    with pytest.raises(ValidationError):
        parse("source:\n  stdin:\ntransform:\n  bogus: value\nsink:\n  stdout:\n")


# ---------------------------------------------------------------------------
# flow — empty lists are ok
# ---------------------------------------------------------------------------

def test_flow_requires_source_and_sink():
    with pytest.raises(ValidationError):
        Flow.model_validate({})


def test_flow_optional_context_and_transform_default_empty():
    f = parse("source:\n  stdin:\nsink:\n  stdout:\n")
    assert f.context == []
    assert f.transform == []


# ---------------------------------------------------------------------------
# flow — from_yaml
# ---------------------------------------------------------------------------

def test_flow_from_yaml(tmp_path):
    p = tmp_path / "flow.yml"
    p.write_text("source:\n  file: src/**/*.py\nsink:\n  stdout:\n")
    f = Flow.from_yaml(p)
    assert isinstance(f.source[0], FileSource)
    assert isinstance(f.sink[0], StdoutSink)


# ---------------------------------------------------------------------------
# registry / type inference
# ---------------------------------------------------------------------------

def test_registry_members():
    assert set(Source.members.values()) == {
        StdinSource, FileSource, TextSource, GithubSource, HttpSource, KafkaSource,
    }
    assert set(Transform.members.values()) == {
        GrepTransform, JqTransform, LlmTransform, SubprocessTransform, TreeSitterTransform,
        BatchTransform, WindowTransform, LinesTransform, RenderTransform,
    }
    assert set(Sink.members.values()) == {StdoutSink, FileSink, KafkaSink}


def test_registry_keyed_by_type():
    assert Source.members["file"] is FileSource
    assert Sink.members["file"] is FileSink


def test_roots_are_not_members():
    assert Source not in Source.members.values()
    assert Transform not in Transform.members.values()
    assert Sink not in Sink.members.values()


def test_registries_are_separate():
    assert FileSink not in Source.members.values()
    assert FileSource not in Sink.members.values()


def test_type_inferred_from_class_name():
    assert FileSource.model_fields["type"].default == "file"
    assert TreeSitterTransform.model_fields["type"].default == "treesitter"
    assert StdoutSink.model_fields["type"].default == "stdout"


def test_explicit_type_not_overridden():
    from typing import Literal

    class WeirdNameSource(Source):
        type: Literal["custom"] = "custom"

    try:
        assert WeirdNameSource.model_fields["type"].default == "custom"
        assert Source.members["custom"] is WeirdNameSource
    finally:
        del Source.members["custom"]


def test_source_dict_explicit_type():
    f = parse("source:\n  - type: file\n    path: a.py\nsink:\n  stdout:\n")
    assert f.source == [FileSource(path=[Path("a.py")])]


def test_unknown_keys_rejected():
    with pytest.raises(ValidationError, match="mode"):
        parse("source:\n  stdin:\ntransform:\n  - grep:\n      pattern: secret\n      mode: any\nsink:\n  stdout:\n")


def test_flows_1_0_examples_parse():
    examples = sorted(Path(__file__).parent.parent.joinpath("examples/flows_1.0").rglob("*.yml"))
    assert examples
    for p in examples:
        Flow.from_yaml(p)
