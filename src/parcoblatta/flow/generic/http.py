from pydantic import BaseModel, Field
from typing import Literal

class HttpSourceSink(BaseModel):
    url: str
    method: Literal["GET", "POST"] = "GET"
    headers: dict[str, str] = Field(default_factory=dict)
