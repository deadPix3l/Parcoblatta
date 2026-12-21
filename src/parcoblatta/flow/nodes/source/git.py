import subprocess
from tempfile import TemporaryDirectory

from parcoblatta.flow.base_models import ScalarModel
from parcoblatta.flow.record import Record
from parcoblatta.flow.validators.list import AutoList
from .base import Source
from .file import FileSource

class GithubSource(ScalarModel, Source):
    repo: AutoList[str]
    branch: str = ""
    host: str = "https://github.com/"
    binary: bool = False

    def read(self):
        """ shallow-clone each repo into a temp dir (removed afterwards) and read every file """
        branch = ["--branch", self.branch] if self.branch else []
        for repo in self.repo:
            with TemporaryDirectory(prefix="parcoblatta-") as tmp:
                subprocess.run(
                    ["git", "clone", "--depth", "1", "--quiet", *branch, self.host + repo, tmp],
                    check=True,
                )
                for record in FileSource(path=tmp, binary=self.binary).read():
                    yield Record(record.content, {"repo": repo, "file": record.meta["file"].relative_to(tmp)})
