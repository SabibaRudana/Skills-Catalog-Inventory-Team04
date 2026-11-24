# schemas.py — the response shapes for the Business Operations import and
# export API. Imports take a plain file upload, not a JSON body.

from pydantic import BaseModel


class RejectedRowResponse(BaseModel):
    row: int
    value: str
    reason: str


class ImportResultResponse(BaseModel):
    added: int
    skipped: int
    rejected: list[RejectedRowResponse]
