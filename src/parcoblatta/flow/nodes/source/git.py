from pathlib import Path
from pydantic import Field

from parcoblatta.flow.base_models import ScalarModel
from parcoblatta.flow.validators.list import AutoList
from .base import Source

class GithubSource(ScalarModel, Source):
    repo: AutoList[str]
    branch: str = ""
    host: str = "https://github.com/"

    def read(self):
        raise NotImplementedError("github source coming soon")
