import logging
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory

from pydantic import Field

from parcoblatta.flow.base_models import ScalarModel
from parcoblatta.flow.record import Record
from parcoblatta.flow.validators.list import AutoList
from .base import Source
from .file import FileSource

logger = logging.getLogger(__name__)

class GithubSource(ScalarModel, Source):
    """ yields files from a shallow clone of each `owner/name` repo """
    repo: AutoList[str]
    path: AutoList[str] = Field(default_factory=lambda: ["."])
    branch: str = ""
    host: str = "https://github.com/"
    binary: bool = False

    def read(self):
        """ shallow-clone each repo into a temp dir (removed afterwards) and read the files matching `path` (relative to the repo root; dir or glob, as in FileSource) """
        branch = ["--branch", self.branch] if self.branch else []
        for repo in self.repo:
            with TemporaryDirectory(prefix="parcoblatta-") as tmp:
                logger.info("cloning %s (branch: %s)", repo, self.branch or "default")
                subprocess.run(
                    ["git", "clone", "--depth", "1", "--quiet", *branch, self.host + repo, tmp],
                    check=True,
                )
                for record in FileSource(path=[Path(tmp) / p for p in self.path], binary=self.binary).read():
                    yield Record(record.content, {"repo": repo, "file": record.meta["file"].relative_to(tmp)})
