import logging
import subprocess
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import IO, Literal
from uuid import uuid4

from pydantic import Field

from parcoblatta.flow.base_models import ScalarModel
from parcoblatta.flow.record import Record
from parcoblatta.flow.validators.list import AutoList

from ..base import Node

logger = logging.getLogger(__name__)

# the same output whatever the user's git config says
_PATCH = ("--patch", "--no-color", "--no-ext-diff", "--no-textconv", "--src-prefix=a/", "--dst-prefix=b/")


class GitNode(ScalarModel, Node):
    """ yields the files or the commits of each git `repo`: a local path, or a URL to clone

    `ref` is a branch, tag or commit. `path` limits the output to some files, dirs or globs.

    `output: files` (default) yields each file as it was committed at `ref`, with meta `repo`,
    `commit` and `file` (relative to the root of the repo). Uncommitted changes are not seen: use
    `file` for those. Files that aren't UTF-8 are skipped, or yielded as `bytes` with `binary: true`.

    `output: commits` yields the history of `ref`, newest first, with meta `repo` and `commit`.
    `ref` can also be a range: `main..HEAD`. Each commit is a dict:
        hash, author, email, date (ISO 8601), message
        patch: its diff, only for `path` if that is set; empty for merges
    """
    repo: AutoList[str] = Field(default_factory=lambda: ["."])
    output: Literal["files", "commits"] = "files"
    ref: str = "HEAD"
    path: AutoList[str] = Field(default_factory=list)
    binary: bool = False

    def read(self):
        for repo in self.repo:
            with self._local(repo) as directory:
                # glob: `*` stops at `/` and `**` doesn't, like the paths of `file`
                git = ["git", "-C", str(directory), "--glob-pathspecs", "-c", "core.quotePath=false"]
                yield from (self._files if self.output == "files" else self._commits)(repo, git)

    @contextmanager
    def _local(self, repo: str) -> Iterator[Path]:
        """ `repo` if it is a directory, else a temporary clone of it """
        directory = Path(repo).expanduser()
        if directory.is_dir():
            yield directory
            return
        with TemporaryDirectory(prefix="parcoblatta-") as tmp:
            logger.info("cloning %s", repo)
            # any other ref could be a commit that a shallow clone doesn't have
            depth = ["--depth", "1"] if self.output == "files" and self.ref == "HEAD" else []
            subprocess.run(["git", "clone", "--bare", "--quiet", *depth, "--", repo, tmp], check=True)
            yield Path(tmp)

    def _files(self, repo: str, git: list[str]) -> Iterator[Record]:
        def run(*args: str) -> bytes:
            return subprocess.run([*git, *args], check=True, stdout=subprocess.PIPE, stdin=subprocess.DEVNULL).stdout

        commit = run("rev-parse", "--verify", "--end-of-options", f"{self.ref}^{{commit}}").decode().strip()
        # a diff against the empty tree lists every file; unlike `ls-tree`, it takes globs
        empty = run("hash-object", "-t", "tree", "--stdin").decode().strip()
        listing = run("diff-tree", "-r", "-z", "--raw", "--no-abbrev", "--no-renames", empty, commit, "--", *self.path)
        entries = listing.split(b"\0")[:-1]
        if not entries:
            logger.warning("no files in %s at %s match %s", repo, self.ref, self.path)
        with subprocess.Popen([*git, "cat-file", "--batch"], stdin=subprocess.PIPE, stdout=subprocess.PIPE) as blobs:
            for info, name in zip(entries[::2], entries[1::2]):
                _, mode, _, blob, _ = info.split()
                if not mode.startswith(b"100"):  # symlink or submodule
                    continue
                content = self._blob(blobs, blob)
                file = Path(name.decode("utf-8", errors="surrogateescape"))
                try:
                    content = content.decode("utf-8")
                except UnicodeDecodeError:
                    if not self.binary:
                        logger.debug("skipping binary file %s", file)
                        continue
                yield Record(content, {"repo": repo, "commit": commit, "file": file})

    @staticmethod
    def _blob(blobs: subprocess.Popen, blob: bytes) -> bytes:
        blobs.stdin.write(blob + b"\n")
        blobs.stdin.flush()
        header = blobs.stdout.readline().split()
        if len(header) != 3:
            raise RuntimeError(f"git could not read {blob.decode()}")
        content = blobs.stdout.read(int(header[2]))
        blobs.stdout.read(1)  # newline after each blob
        return content

    def _commits(self, repo: str, git: list[str]) -> Iterator[Record]:
        mark = uuid4().hex  # can't be in a message or patch, unlike any fixed separator
        command = [
            *git, "log", *_PATCH, "--no-show-signature", "--encoding=UTF-8",
            f"--format={mark}%H%x00%an%x00%ae%x00%aI%x00%B%x00", "--end-of-options", self.ref, "--", *self.path,
        ]
        with subprocess.Popen(command, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE) as log:
            for text in _split(log.stdout, mark.encode()):
                commit, author, email, date, message, patch = text.decode("utf-8", errors="replace").split("\0", 5)
                yield Record({
                    "hash": commit,
                    "author": author,
                    "email": email,
                    "date": date,
                    "message": message.rstrip("\n"),
                    "patch": patch.lstrip("\n"),
                }, {"repo": repo, "commit": commit})
        if log.returncode:
            raise subprocess.CalledProcessError(log.returncode, command)


def _split(lines: IO[bytes], mark: bytes) -> Iterator[bytes]:
    """ the text after each line that starts with `mark`, one at a time """
    chunk: list[bytes] = []
    for line in lines:
        if line.startswith(mark):
            if chunk:
                yield b"".join(chunk)
            chunk = [line.removeprefix(mark)]
        else:
            chunk.append(line)
    if chunk:
        yield b"".join(chunk)
