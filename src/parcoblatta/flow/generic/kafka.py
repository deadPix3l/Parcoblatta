from typing import Annotated
from pydantic import BaseModel, BeforeValidator
from ..validators.list import ensure_list

class Kafka(BaseModel):
    bootstrap_servers: Annotated[ list[str], BeforeValidator(ensure_list) ] = "kafka:9092"
    topic: str
    client_id: str = "parcoblatta"

