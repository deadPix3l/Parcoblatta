from ..generic.file import TextFiles

class Source(TextFiles):
    stdin: bool = False
    github: str | None = None

