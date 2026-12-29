import json
import logging
import subprocess

from parcoblatta.flow.base_models import ScalarModel

from ..base import Node

logger = logging.getLogger(__name__)


class SubprocessNode(ScalarModel, Node):
    """ run `command` in a shell for each record: content goes to stdin, stdout becomes the content

    Pipes and redirects work: `"grep def | wc -l"`. Content that isn't `str` or `bytes` is sent
    as JSON. Trailing newlines are stripped from the output, like `$(...)`; stderr is not captured.
    A non-zero exit is logged and the output is kept, since `grep` and linters use it for results.
    As a sink, stdout is discarded.
    """
    command: str

    def __call__(self, content):
        if not isinstance(content, (str, bytes)):
            content = json.dumps(content, default=str)
        if isinstance(content, str):
            content = content.encode("utf-8")
        result = subprocess.run(self.command, shell=True, input=content, stdout=subprocess.PIPE)
        if result.returncode:
            logger.warning("%r exited with %d", self.command, result.returncode)
        yield result.stdout.decode("utf-8", errors="replace").rstrip("\n")

    def write(self, record):
        for _ in self(record):
            pass
