from fastapi import APIRouter, Depends
from fastapi.responses import FileResponse

from sqlalchemy.ext.asyncio import AsyncSession

from src.database.connection import get_db

from src.controllers.report_controller import (
    ReportController
)

from src.schemas.report_api_schema import (
    ReportResponse,
    ReportContentResponse,
    ReportGenerateResponse,
    ReportDeleteResponse
)

from src.runtime.report_task_manager import (
    report_task_manager
)


router = APIRouter(
    prefix="/api/reports",
    tags=["Reports"]
)

@router.get(
    "",
    response_model=list[ReportResponse]
)
async def get_reports(
    db: AsyncSession = Depends(get_db)
):

    return await ReportController.get_reports(
        db=db
    )


@router.get(
    "/generation-status",
    response_model=list[int]
)
async def get_generation_status():

    return report_task_manager.get_pending_session_ids()



@router.get(
    "/session/{session_id}",
    response_model=list[ReportResponse]
)
async def get_session_reports(
    session_id: int,
    db: AsyncSession = Depends(get_db)
):

    return await ReportController.get_session_reports(
        db=db,
        session_id=session_id
    )


@router.post(
    "/session/{session_id}/generate",
    response_model=ReportGenerateResponse,
    status_code=202
)
async def generate_report(
    session_id: int,
    db: AsyncSession = Depends(get_db)
):

    return await ReportController.generate_report(
        db=db,
        session_id=session_id
    )

@router.get(
    "/{report_id}",
    response_model=ReportResponse
)
async def get_report(
    report_id: int,
    db: AsyncSession = Depends(get_db)
):

    return await ReportController.get_report(
        db=db,
        report_id=report_id
    )


@router.get(
    "/{report_id}/content",
    response_model=ReportContentResponse
)
async def get_report_content(
    report_id: int,
    db: AsyncSession = Depends(get_db)
):

    return await ReportController.get_report_content(
        db=db,
        report_id=report_id
    )


@router.get(
    "/{report_id}/download"
)
async def download_report(
    report_id: int,
    db: AsyncSession = Depends(get_db)
):

    report = await ReportController.get_report(
        db=db,
        report_id=report_id
    )

    file_path = ReportController.resolve_report_path(
        report
    )

    return FileResponse(
        path=file_path,
        media_type="text/markdown; charset=utf-8",
        filename=(
            f"meetlate-session-{report.session_id}"
            f"-report-{report.id}.md"
        )
    )


@router.delete(
    "/{report_id}",
    response_model=ReportDeleteResponse
)
async def delete_report(
    report_id: int,
    db: AsyncSession = Depends(get_db)
):

    return await ReportController.delete_report(
        db=db,
        report_id=report_id
    )