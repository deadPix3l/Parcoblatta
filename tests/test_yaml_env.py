import pytest
from ruamel.yaml.error import YAMLError

from parcoblatta.flow import Flow


def test_env(monkeypatch):
    monkeypatch.setenv("PB_TEXT", "a: b")
    monkeypatch.setenv("PB_N", "3")
    flow = Flow.model_validate_yaml(
        "source: {text: [!env PB_TEXT, c]}\ntransform: {lines: !env PB_N}\nsink: {stdout: }\n"
    )
    assert [r.content for r in flow.source[0].read()] == ["a: b", "c"]
    assert flow.transform[0].n == 3


def test_env_unset(monkeypatch):
    monkeypatch.delenv("PB_TEXT", raising=False)
    with pytest.raises(YAMLError, match="'PB_TEXT' is not set"):
        Flow.model_validate_yaml("source: {text: !env PB_TEXT}\nsink: {stdout: }\n")


@pytest.mark.parametrize("value, expected", [
    ("Bearer {env: PB_KEY}", "Bearer s3cret"),
    ("{env:PB_USER}:{env: PB_KEY}@{host}", "me:s3cret@{host}"),
])
def test_env_partial(monkeypatch, value, expected):
    monkeypatch.setenv("PB_USER", "me")
    monkeypatch.setenv("PB_KEY", "s3cret")
    flow = Flow.model_validate_yaml(
        f'source: {{http: {{url: x, headers: {{Authorization: !env "{value}"}}}}}}\nsink: {{stdout: }}\n'
    )
    assert flow.source[0].headers == {"Authorization": expected}


def test_env_partial_unset(monkeypatch):
    monkeypatch.delenv("PB_KEY", raising=False)
    with pytest.raises(YAMLError, match="'PB_KEY' is not set"):
        Flow.model_validate_yaml('source: {text: !env "Bearer {env: PB_KEY}"}\nsink: {stdout: }\n')
