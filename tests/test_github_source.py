import subprocess
from pathlib import Path

import pytest

from parcoblatta.flow.nodes import GithubSource


@pytest.fixture
def host(tmp_path):
    """ a local `owner/repo` git repo, cloned via file:// so no network is needed """
    repo = tmp_path / "owner" / "repo"
    (repo / "src").mkdir(parents=True)
    (repo / "README.md").write_text("readme")
    (repo / "src" / "a.py").write_text("print(1)")
    (repo / "logo.png").write_bytes(b"\x89PNG")
    git = ["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@t"]
    subprocess.run(["git", "init", "-q", "-b", "main", str(repo)], check=True)
    subprocess.run([*git, "add", "."], check=True)
    subprocess.run([*git, "commit", "-qm", "init"], check=True)
    subprocess.run([*git, "checkout", "-qb", "other"], check=True)
    (repo / "other.txt").write_text("other")
    subprocess.run([*git, "add", "."], check=True)
    subprocess.run([*git, "commit", "-qm", "other"], check=True)
    subprocess.run([*git, "checkout", "-q", "main"], check=True)
    return tmp_path.as_uri() + "/"


def test_clones_and_reads_every_file(host):
    records = list(GithubSource(repo="owner/repo", host=host).read())
    assert records == [
        {"file": Path("README.md"), "content": "readme", "repo": "owner/repo"},
        {"file": Path("src/a.py"), "content": "print(1)", "repo": "owner/repo"},
    ]


def test_binary_option_passed_through(host):
    records = list(GithubSource(repo="owner/repo", host=host, binary=True).read())
    assert {"file": Path("logo.png"), "content": b"\x89PNG", "repo": "owner/repo"} in records


def test_branch(host):
    records = GithubSource(repo="owner/repo", branch="other", host=host).read()
    assert Path("other.txt") in [r["file"] for r in records]


def test_temp_dir_removed_after_reading(host, monkeypatch):
    seen = []
    real_run = subprocess.run
    monkeypatch.setattr(subprocess, "run", lambda cmd, **kw: seen.append(Path(cmd[-1])) or real_run(cmd, **kw))
    list(GithubSource(repo="owner/repo", host=host).read())
    assert seen and not seen[0].exists()


def test_missing_repo_fails_loudly(host):
    with pytest.raises(subprocess.CalledProcessError):
        list(GithubSource(repo="owner/nope", host=host).read())
