from .base import Sink

class GitSink(Sink):
    branch: str = ""
    commit_message: str = ""
    push: bool = False

