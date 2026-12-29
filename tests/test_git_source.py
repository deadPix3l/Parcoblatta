import subprocess
from pathlib import Path

import pytest

from parcoblatta.flow.base import Flow
from parcoblatta.flow.nodes import GitNode


def git(repo, *args):
    return subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True, text=True).stdout.strip()


def commit(repo, message, **files):
    for name, content in files.items():
        file = repo / name.replace("__", "/").replace("_py", ".py")
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_bytes(content if isinstance(content, bytes) else content.encode())
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "--allow-empty", "-m", message)
    return git(repo, "rev-parse", "HEAD")


@pytest.fixture
def repo(tmp_path, monkeypatch):
    """ repo with two commits on `main`, the first tagged `v1` """
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", str(tmp_path / "gitconfig"))
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    path = tmp_path / "repo"
    subprocess.run(["git", "init", "-q", "-b", "main", str(path)], check=True)
    git(path, "config", "--global", "user.name", "Zoë")
    git(path, "config", "--global", "user.email", "z@example.com")
    commit(path, "first", a_py="old\n", src__b_py="b\n", src__deep__é_py="é\r\n", data=b"\xff\x00")
    git(path, "tag", "v1")
    commit(path, "second\n\nbody 1\n\nbody 2", a_py="new\n")
    return path


def files(**config):
    return {str(r.meta["file"]): r.content for r in GitNode(**config).read()}


def messages(**config):
    return [r.content["message"] for r in GitNode(output="commits", **config).read()]


def test_files(repo):
    head = git(repo, "rev-parse", "HEAD")
    records = list(GitNode(repo=str(repo)).read())
    assert {str(r.meta["file"]): r.content for r in records} == {"a.py": "new\n", "src/b.py": "b\n", "src/deep/é.py": "é\r\n"}
    assert records[0].meta == {"repo": str(repo), "commit": head, "file": Path("a.py")}


def test_files_are_read_from_ref_not_disk(repo):
    (repo / "a.py").write_text("uncommitted\n")
    (repo / "untracked.py").write_text("x")
    assert files(repo=str(repo), path="a.py") == {"a.py": "new\n"}
    assert files(repo=str(repo), path="a.py", ref="v1") == {"a.py": "old\n"}
    assert "untracked.py" not in files(repo=str(repo))


@pytest.mark.parametrize("path, expected", [
    ("src", {"src/b.py", "src/deep/é.py"}),
    ("src/*.py", {"src/b.py"}),
    ("src/**/*.py", {"src/b.py", "src/deep/é.py"}),
    ("**/*.py", {"a.py", "src/b.py", "src/deep/é.py"}),
    (["a.py", "src/deep"], {"a.py", "src/deep/é.py"}),
    ("nope", set()),
])
def test_path(repo, path, expected):
    assert files(repo=str(repo), path=path).keys() == expected


def test_binary(repo):
    assert files(repo=str(repo), binary=True)["data"] == b"\xff\x00"


def test_symlinks_are_skipped(repo):
    (repo / "link.py").symlink_to("a.py")
    commit(repo, "link")
    assert "link.py" not in files(repo=str(repo))


def test_commits(repo):
    head = git(repo, "rev-parse", "HEAD")
    second, first = GitNode(repo=str(repo), output="commits").read()
    assert second.meta == {"repo": str(repo), "commit": head}
    assert second.content.pop("date").startswith("20")
    patch = second.content.pop("patch")
    assert second.content == {
        "hash": head, "author": "Zoë", "email": "z@example.com", "message": "second\n\nbody 1\n\nbody 2",
    }
    assert patch.startswith("diff --git a/a.py b/a.py\n")
    assert patch.endswith("-old\n+new\n")
    assert "+++ b/src/deep/é.py\n" in first.content["patch"]


def test_commit_patch_applies(repo, tmp_path):
    [record] = GitNode(repo=str(repo), output="commits", ref="v1..main").read()
    git(repo, "checkout", "-q", "v1")
    (tmp_path / "p").write_bytes(record.content["patch"].encode())
    git(repo, "apply", str(tmp_path / "p"))
    assert (repo / "a.py").read_text() == "new\n"


def test_commit_range_and_path(repo):
    assert messages(repo=str(repo), ref="v1") == ["first"]
    assert messages(repo=str(repo), path="src/**/*.py") == ["first"]
    [record] = GitNode(repo=str(repo), output="commits", path="src/b.py").read()
    assert record.content["patch"].count("diff --git") == 1


def test_empty_commit_and_message(repo):
    git(repo, "commit", "-q", "--allow-empty", "--allow-empty-message", "-m", "")
    record = next(GitNode(repo=str(repo), output="commits").read())
    assert (record.content["message"], record.content["patch"]) == ("", "")


def test_user_git_config_does_not_change_patches(repo):
    [before] = GitNode(repo=str(repo), output="commits", ref="v1..main").read()
    for option in ("diff.noprefix=true", "color.ui=always", "diff.external=false", "log.showSignature=true"):
        git(repo, "config", *option.split("="))
    [after] = GitNode(repo=str(repo), output="commits", ref="v1..main").read()
    assert after == before


@pytest.mark.parametrize("ref", ["HEAD", "v1"])
def test_url_is_cloned(repo, ref):
    url = repo.as_uri()
    assert files(repo=url, ref=ref, path="a.py") == {"a.py": "new\n" if ref == "HEAD" else "old\n"}
    assert messages(repo=url)[-1] == "first"


@pytest.mark.parametrize("config", [
    {"ref": "nope"},
    {"ref": "nope", "output": "commits"},
    {"ref": "--output=pwned", "output": "commits"},
    {"ref": "v1..main"},
])
def test_bad_ref_raises(repo, config):
    with pytest.raises(subprocess.CalledProcessError):
        list(GitNode(repo=str(repo), **config).read())
    assert not (repo / "pwned").exists()


def test_missing_repo_raises(tmp_path):
    with pytest.raises(subprocess.CalledProcessError):
        list(GitNode(repo=str(tmp_path / "nope")).read())


def test_flow_in_working_directory(repo, monkeypatch, capsys):
    monkeypatch.chdir(repo)
    Flow.model_validate_yaml(
        "source: {git: {output: commits}}\ntransform:\n  - limit: 1\n  - render: '{{ content.message }}'\nsink: {stdout: }\n"
    ).run()
    assert capsys.readouterr().out == "second\n\nbody 1\n\nbody 2\n"
    assert Flow.model_validate_yaml("source: {git: }\nsink: {stdout: }\n").source == [GitNode(repo=".")]
