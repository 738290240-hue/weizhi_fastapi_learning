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
    BatchMoveRequest,
    BatchTagRequest,
    BatchUpdateResult,
    DeleteResult,
    FavoriteUpdate,
    FileMetadataUpdate,
    FilePreview,
    FileRecord,
)
from app.files.service import (
    batch_add_tags,
    batch_delete_files,
    batch_move_folder,
    delete_file,
    get_download_path,
    list_folders,
    list_files,
    list_tags,
    preview_file,
    save_upload,
    set_favorite,
    update_file_metadata,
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
    folder: str | None = None,
    tag: str | None = None,
    settings: Settings = Depends(get_settings),
) -> list[FileRecord]:
    """返回文件列表。"""
    return list_files(settings, asset_type=asset_type, favorite=favorite, folder=folder, tag=tag)


@router.delete("/batch", response_model=BatchDeleteResult)
def remove_files_batch(
    payload: BatchDeleteRequest,
    settings: Settings = Depends(get_settings),
) -> BatchDeleteResult:
    """批量删除文件。"""
    return batch_delete_files(payload.ids, settings)


@router.patch("/batch/folder", response_model=BatchUpdateResult)
def move_files_batch(
    payload: BatchMoveRequest,
    settings: Settings = Depends(get_settings),
) -> BatchUpdateResult:
    """批量移动文件到同一个文件夹。"""
    return batch_move_folder(payload.ids, payload.folder, settings)


@router.patch("/batch/tags", response_model=BatchUpdateResult)
def tag_files_batch(
    payload: BatchTagRequest,
    settings: Settings = Depends(get_settings),
) -> BatchUpdateResult:
    """批量给文件添加标签。"""
    return batch_add_tags(payload.ids, payload.tags, settings)


@router.get("/folders", response_model=list[str])
def get_folders(settings: Settings = Depends(get_settings)) -> list[str]:
    """返回当前所有文件夹。"""
    return list_folders(settings)


@router.get("/tags", response_model=list[str])
def get_tags(settings: Settings = Depends(get_settings)) -> list[str]:
    """返回当前所有标签。"""
    return list_tags(settings)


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


@router.patch("/{file_id}/metadata", response_model=FileRecord)
def update_metadata(
    file_id: str,
    payload: FileMetadataUpdate,
    settings: Settings = Depends(get_settings),
) -> FileRecord:
    """更新文件夹、标签和备注。"""
    return update_file_metadata(file_id, payload, settings)


@router.delete("/{file_id}", response_model=DeleteResult)
def remove_file(
    file_id: str,
    settings: Settings = Depends(get_settings),
) -> DeleteResult:
    """删除文件。"""
    return delete_file(file_id, settings)
