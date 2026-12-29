import pytest
import yaml

from parcoblatta.flow import Flow


def load(tmp_path, **files):
    for name, text in files.items():
        path = tmp_path / f"{name.replace('__', '/')}.yml"
        path.parent.mkdir(exist_ok=True)
        path.write_text(text)
    return Flow.from_yaml(tmp_path / "flow.yml")


def test_include_is_relative_to_the_including_file(tmp_path, monkeypatch):
    monkeypatch.setenv("PB_TEXT", "hi")
    flow = load(
        tmp_path,
        flow="source: !include sub/source.yml\nsink: {stdout: }\n",
        sub__source="text: !include text.yml\n",
        sub__text="!env PB_TEXT\n",
    )
    assert [r.content for r in flow.source[0].read()] == ["hi"]


def test_included_list_is_spliced(tmp_path):
    flow = load(
        tmp_path,
        flow="source: {text: a}\ntransform:\n  - !include steps.yml\n  - !include one.yml\n  - limit: 1\nsink: {stdout: }\n",
        steps="- lines: 2\n- json:\n",
        one="lines: 3\n",
    )
    assert [t.type for t in flow.transform] == ["lines", "json", "lines", "limit"]


def test_include_from_string_is_relative_to_cwd(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "sink.yml").write_text("stdout:\n")
    assert Flow.model_validate_yaml("source: {text: a}\nsink: !include sink.yml\n").sink[0].type == "stdout"


@pytest.mark.parametrize("included, error", [
    ("!include flow.yml", "includes itself"),
    ("!include nope.yml", "cannot include .*nope.yml.*No such file"),
])
def test_bad_include(tmp_path, included, error):
    with pytest.raises(yaml.YAMLError, match=error):
        load(tmp_path, flow="source: !include a.yml\nsink: {stdout: }\n", a=included)
