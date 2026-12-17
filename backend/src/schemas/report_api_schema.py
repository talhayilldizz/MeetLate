from typing import Literal
from pydantic import BaseModel, ConfigDict


class ReportResponse(BaseModel):
    model_config = ConfigDict(
        from_attributes=True
    )
    id: int
    session_id: int
    title: str
    format: Literal["md"]
    status: Literal["completed"]
    created_at: str


class ReportContentResponse(BaseModel):
    report_id: int
    session_id: int
    title: str
    content: str

class ReportGenerateResponse(BaseModel):
    session_id: int
    status: Literal["scheduled"]
    message: str


class ReportDeleteResponse(BaseModel):
    report_id: int
    session_id: int
    status: Literal["deleted"]
    files_removed: bool