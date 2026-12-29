from parcoblatta.flow.nodes.base import Node
from parcoblatta.flow.record import Record
from parcoblatta.utils.decorators import json_or_string

class StdoutNode(Node):
    """ print each record; non-`str` content is written as JSON """

    @json_or_string
    def write(self, record: str) -> None:
        print(record)

class StdinNode(Node):
    """ yields all of stdin as one `Record`; split it with `lines` """

    def read(self):
        yield Record(sys.stdin.read())
