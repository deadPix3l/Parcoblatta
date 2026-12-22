from pydantic import Field

from parcoblatta.flow.validators.list import AutoList
from .base import Sink

class KafkaSink(Sink):
    bootstrap_servers: AutoList[str] = Field( default_factory=lambda: ["kafka:9092"])
    topic: AutoList[str]
    client_id: str = "parcoblatta"

    def write(self, record: str) -> None:
        raise NotImplementedError("Kafka coming soon")
