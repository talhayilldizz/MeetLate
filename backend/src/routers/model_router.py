from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from src.database.connection import get_db
from src.controllers.model_controller import ModelController
from src.schemas.model_schema import ModelCatalogItem
from src.schemas.model_schema import ModelInventoryItem
from src.schemas.model_schema import HardwareInfo
from src.schemas.model_schema import (
    ModelDownloadRequest,
    ModelDownloadResponse
)
from src.schemas.model_schema import ModelDeleteResponse


router = APIRouter(
    prefix="/api/models",
    tags=["Models"]
)


@router.get("/status")
async def get_model_status():

    return ModelController.get_status()


@router.post("/preload")
async def preload_models(
    force: bool = False,
    db: AsyncSession = Depends(get_db)
):

    return await ModelController.preload(
        db,
        force
    )

@router.get("/catalog", response_model=list[ModelCatalogItem])
async def get_model_catalog():
    return ModelController.get_catalog()


@router.get(
    "/inventory",
    response_model=list[ModelInventoryItem]
)
async def get_model_inventory(
    db: AsyncSession = Depends(get_db)
):
    return await ModelController.get_inventory(db)

@router.get(
    "/hardware",
    response_model=HardwareInfo
)
async def get_hardware():
    return await ModelController.get_hardware()


@router.get(
    "/downloads",
    response_model=list[ModelDownloadResponse]
)
async def get_downloads():
    return ModelController.get_downloads()


@router.get(
    "/downloads/{download_id}",
    response_model=ModelDownloadResponse
)
async def get_download(download_id: str):
    return await ModelController.get_download(
        download_id
    )


@router.post(
    "/downloads",
    response_model=ModelDownloadResponse,
    status_code=202
)
async def start_download(
    data: ModelDownloadRequest,
    db: AsyncSession = Depends(get_db)
):

    return await ModelController.start_download(
        db=db,
        model_id=data.model_id
    )


@router.delete(
    "/downloads/{download_id}",
    response_model=ModelDownloadResponse,
    status_code=202
)
async def cancel_download(download_id: str):

    return ModelController.cancel_download(
        download_id
    )

@router.delete(
    "/installed/{model_id}",
    response_model=ModelDeleteResponse
)
async def delete_model(
    model_id: str,
    db: AsyncSession = Depends(get_db)
):

    return await ModelController.delete_model(
        db=db,
        model_id=model_id
    )