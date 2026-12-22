from pydantic import BaseModel
from dataclasses import replace

class Transform(BaseModel):
    def stream(self, records):
        """ default: `self(record.content)` for each record; each output keeps that record's meta

        Override to keep state across records or to read/write meta.
        """
        for record in records:
            for content in self(record.content):
                yield replace(record, content=content)
