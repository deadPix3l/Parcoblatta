from pydantic import BaseModel

class Transform(BaseModel):
    def stream(self, records):
        pass
