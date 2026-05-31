"""文件 API 路由模块。

使用 FastAPI 官方推荐的 APIRouter，把文件相关接口组织在独立模块里。
"""

from fastapi import APIRouter, Depends, UploadFile, status
from fastapi.responses import FileResponse

from app.core.config import Settings, get_settings
from app.files.models import (
    AssetType,
    BatchDeleteRequest,
    BatchDeleteResult,
    DeleteResult,
    FavoriteUpdate,
    FilePreview,
    FileRecord,
)
from app.files.service import (
    batch_delete_files,
    delete_file,
    get_download_path,
    list_files,
    preview_file,
    save_upload,
    set_favorite,
)


router = APIRouter(prefix="/api/files", tags=["files"])


@router.post("/upload", response_model=FileRecord, status_code=status.HTTP_201_CREATED)
async def upload_file(
    file: UploadFile,
    settings: Settings = Depends(get_settings),
) -> FileRecord:
    """上传文件并保存元数据。"""
    return await save_upload(file, settings)


@router.get("", response_model=list[FileRecord])
def get_files(
    asset_type: AssetType | None = None,
    favorite: bool | None = None,
    settings: Settings = Depends(get_settings),
) -> list[FileRecord]:
    """返回文件列表。"""
    return list_files(settings, asset_type=asset_type, favorite=favorite)


@router.delete("/batch", response_model=BatchDeleteResult)
def remove_files_batch(
    payload: BatchDeleteRequest,
    settings: Settings = Depends(get_settings),
) -> BatchDeleteResult:
    """批量删除文件。"""
    return batch_delete_files(payload.ids, settings)


@router.get("/{file_id}/preview", response_model=FilePreview)
def get_file_preview(
    file_id: str,
    settings: Settings = Depends(get_settings),
) -> FilePreview:
    """返回文件预览。"""
    return preview_file(file_id, settings)


@router.get("/{file_id}/download")
def download_file(
    file_id: str,
    settings: Settings = Depends(get_settings),
) -> FileResponse:
    """下载文件。"""
    path, record = get_download_path(file_id, settings)
    return FileResponse(
        path=path,
        filename=record.original_filename,
        media_type="application/octet-stream",
    )


@router.patch("/{file_id}/favorite", response_model=FileRecord)
def update_favorite(
    file_id: str,
    payload: FavoriteUpdate,
    settings: Settings = Depends(get_settings),
) -> FileRecord:
    """更新收藏状态。"""
    return set_favorite(file_id, payload.favorite, settings)


@router.delete("/{file_id}", response_model=DeleteResult)
def remove_file(
    file_id: str,
    settings: Settings = Depends(get_settings),
) -> DeleteResult:
    """删除文件。"""
    return delete_file(file_id, settings)
