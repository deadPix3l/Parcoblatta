import subprocess
from pathlib import Path

import pytest

from parcoblatta.flow.nodes import GithubSource
from parcoblatta.flow.record import Record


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
        Record("readme", {"repo": "owner/repo", "file": Path("README.md")}),
        Record("print(1)", {"repo": "owner/repo", "file": Path("src/a.py")}),
    ]


def test_binary_option_passed_through(host):
    records = list(GithubSource(repo="owner/repo", host=host, binary=True).read())
    assert Record(b"\x89PNG", {"repo": "owner/repo", "file": Path("logo.png")}) in records


def test_branch(host):
    records = GithubSource(repo="owner/repo", branch="other", host=host).read()
    assert Path("other.txt") in [r.meta["file"] for r in records]


def test_temp_dir_removed_after_reading(host, monkeypatch):
    seen = []
    real_run = subprocess.run
    monkeypatch.setattr(subprocess, "run", lambda cmd, **kw: seen.append(Path(cmd[-1])) or real_run(cmd, **kw))
    list(GithubSource(repo="owner/repo", host=host).read())
    assert seen and not seen[0].exists()


def test_missing_repo_fails_loudly(host):
    with pytest.raises(subprocess.CalledProcessError):
        list(GithubSource(repo="owner/nope", host=host).read())


def test_path_glob(host):
    records = list(GithubSource(repo="owner/repo", host=host, path="**/*.py").read())
    assert records == [Record("print(1)", {"repo": "owner/repo", "file": Path("src/a.py")})]


def test_path_dir_and_file(host):
    records = GithubSource(repo="owner/repo", host=host, path=["src", "README.md"]).read()
    assert [r.meta["file"] for r in records] == [Path("src/a.py"), Path("README.md")]


def test_path_no_match_fails_loudly(host):
    with pytest.raises(FileNotFoundError):
        list(GithubSource(repo="owner/repo", host=host, path="*.rs").read())
