
from pathlib import Path

from parcoblatta.flow.base_models import ScalarModel
from parcoblatta.flow.validators.list import AutoList
from .base import Source

class FileSource(ScalarModel, Source):
    path: AutoList[Path]


class TextSource(ScalarModel, Source):
    content: AutoList[str] 
