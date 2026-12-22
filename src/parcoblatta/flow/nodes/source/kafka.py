from pydantic import Field

from parcoblatta.flow.validators.list import AutoList
from .base import Source


class KafkaSource(Source):
    bootstrap_servers: AutoList[str] = Field(default_factory=lambda: ["kafka:9092"])
    topic: AutoList[str]
    group_id: str = "parcoblatta"

    def read(self):
        raise NotImplementedError("kafka source coming soon")
