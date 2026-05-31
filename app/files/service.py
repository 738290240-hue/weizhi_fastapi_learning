"""文件业务服务模块。

服务层封装上传、预览、下载和删除逻辑，路由层只负责接收 HTTP 请求。
"""

from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from fastapi import UploadFile

from app.core.config import Settings
from app.core.errors import AppError
from app.files.models import (
    AssetType,
    BatchDeleteResult,
    BatchUpdateResult,
    DeleteResult,
    FileMetadataUpdate,
    FilePreview,
    FileRecord,
)
from app.files.storage import (
    ensure_storage,
    find_record,
    load_records,
    safe_file_path,
    update_records,
)


def get_extension(filename: str) -> str:
    """提取小写扩展名，不包含点号。"""
    return Path(filename).suffix.lower().lstrip(".")


def classify_asset_type(file_type: str) -> AssetType:
    """根据扩展名判断素材类型。

    分类逻辑放在服务层，是因为它属于业务规则，而不是 HTTP 路由细节。
    """
    if file_type in {"png", "jpg", "jpeg", "gif", "webp"}:
        return AssetType.IMAGE
    if file_type in {"mp3", "wav", "m4a", "ogg"}:
        return AssetType.AUDIO
    return AssetType.DOCUMENT


def normalize_optional_text(value: str | None) -> str | None:
    """清理可选文本字段；空白内容统一保存为 None。"""
    if value is None:
        return None
    cleaned = value.strip()
    return cleaned or None


def normalize_tags(tags: list[str]) -> list[str]:
    """清理标签列表，去掉空白项并保持首次出现顺序去重。"""
    normalized: list[str] = []
    seen: set[str] = set()
    for tag in tags:
        cleaned = tag.strip()
        if not cleaned or cleaned in seen:
            continue
        seen.add(cleaned)
        normalized.append(cleaned)
    return normalized


def build_record(
    *,
    file_id: str,
    original_filename: str,
    saved_filename: str,
    file_type: str,
    size: int,
) -> FileRecord:
    """创建文件元数据记录。"""
    return FileRecord(
        id=file_id,
        original_filename=original_filename,
        saved_filename=saved_filename,
        file_type=file_type,
        asset_type=classify_asset_type(file_type),
        size=size,
        uploaded_at=datetime.now(timezone.utc),
        preview_url=f"/api/files/{file_id}/preview",
        download_url=f"/api/files/{file_id}/download",
        favorite=False,
    )


async def save_upload(file: UploadFile, settings: Settings) -> FileRecord:
    """保存上传文件并更新索引。

    文件名来自用户输入，不能直接用于磁盘保存；这里使用 UUID 生成保存名。
    """
    original_filename = Path(file.filename or "").name
    file_type = get_extension(original_filename)
    if file_type not in settings.allowed_extensions:
        raise AppError(
            400,
            "UNSUPPORTED_FILE_TYPE",
            "不支持的文件类型",
            {"allowed": sorted(settings.allowed_extensions)},
        )

    ensure_storage(settings)
    file_id = uuid4().hex
    saved_filename = f"{file_id}.{file_type}"
    target_path = safe_file_path(settings, saved_filename)

    try:
        size = 0
        with target_path.open("wb") as output:
            while chunk := await file.read(1024 * 1024):
                size += len(chunk)
                if size > settings.max_upload_bytes:
                    raise AppError(
                        413,
                        "FILE_TOO_LARGE",
                        "文件超过上传大小限制",
                        {"max_upload_bytes": settings.max_upload_bytes},
                    )
                output.write(chunk)

        record = build_record(
            file_id=file_id,
            original_filename=original_filename,
            saved_filename=saved_filename,
            file_type=file_type,
            size=size,
        )

        def append_record(records: list[FileRecord]) -> FileRecord:
            records.append(record)
            return record

        return update_records(settings, append_record)
    except Exception:
        # 文件内容和索引必须一起成功；任何一步失败都清理刚写入的物理文件。
        if target_path.exists():
            target_path.unlink()
        raise


def list_files(
    settings: Settings,
    asset_type: AssetType | None = None,
    favorite: bool | None = None,
    folder: str | None = None,
    tag: str | None = None,
) -> list[FileRecord]:
    """返回文件记录，支持按素材类型和收藏状态筛选。"""
    records = load_records(settings)
    if asset_type is not None:
        records = [item for item in records if item.asset_type == asset_type]
    if favorite is not None:
        records = [item for item in records if item.favorite is favorite]
    if folder is not None:
        if folder == "__none__":
            records = [item for item in records if item.folder is None]
        else:
            records = [item for item in records if item.folder == folder]
    if tag is not None:
        records = [item for item in records if tag in item.tags]
    return sorted(records, key=lambda item: item.uploaded_at, reverse=True)


def preview_file(file_id: str, settings: Settings) -> FilePreview:
    """返回文件预览内容。

    第一阶段只对文本类文件读取内容，PDF 先返回提示，后续可替换为文本抽取。
    """
    record = find_record(settings, file_id)
    if record.file_type == "pdf":
        return FilePreview(
            id=record.id,
            file_type=record.file_type,
            content="PDF 文件已上传，可下载查看",
            truncated=False,
        )

    if record.asset_type in {AssetType.IMAGE, AssetType.AUDIO}:
        return FilePreview(
            id=record.id,
            file_type=record.file_type,
            content=f"{record.asset_type.value} 文件已上传，可下载查看",
            truncated=False,
        )

    path = safe_file_path(settings, record.saved_filename)
    if not path.exists():
        raise AppError(404, "FILE_NOT_FOUND", "文件不存在", {"file_id": file_id})

    with path.open("rb") as input_file:
        # 多读 1 个字节用于判断是否截断，而不是读取整个大文件。
        raw = input_file.read(settings.preview_bytes + 1)

    truncated = len(raw) > settings.preview_bytes
    content_bytes = raw[: settings.preview_bytes]
    return FilePreview(
        id=record.id,
        file_type=record.file_type,
        content=content_bytes.decode("utf-8", errors="replace"),
        truncated=truncated,
    )


def get_download_path(file_id: str, settings: Settings) -> tuple[Path, FileRecord]:
    """返回可下载文件的安全路径和元数据。"""
    record = find_record(settings, file_id)
    path = safe_file_path(settings, record.saved_filename)
    if not path.exists():
        raise AppError(404, "FILE_NOT_FOUND", "文件不存在", {"file_id": file_id})
    return path, record


def delete_file(file_id: str, settings: Settings) -> DeleteResult:
    """删除物理文件并从索引移除记录。"""
    def remove_record(records: list[FileRecord]) -> DeleteResult:
        record = next((item for item in records if item.id == file_id), None)
        if record is None:
            raise AppError(404, "FILE_NOT_FOUND", "文件不存在", {"file_id": file_id})

        path = safe_file_path(settings, record.saved_filename)
        if path.exists():
            path.unlink()

        records[:] = [item for item in records if item.id != file_id]
        return DeleteResult(deleted=True, id=file_id)

    return update_records(settings, remove_record)


def set_favorite(file_id: str, favorite: bool, settings: Settings) -> FileRecord:
    """更新单个文件的收藏状态。"""
    def update_favorite(records: list[FileRecord]) -> FileRecord:
        for index, record in enumerate(records):
            if record.id == file_id:
                updated = record.model_copy(update={"favorite": favorite})
                records[index] = updated
                return updated
        raise AppError(404, "FILE_NOT_FOUND", "文件不存在", {"file_id": file_id})

    return update_records(settings, update_favorite)


def update_file_metadata(file_id: str, payload: FileMetadataUpdate, settings: Settings) -> FileRecord:
    """更新单个文件的文件夹、标签和备注。"""
    folder = normalize_optional_text(payload.folder)
    tags = normalize_tags(payload.tags)
    note = normalize_optional_text(payload.note)

    def update_metadata(records: list[FileRecord]) -> FileRecord:
        for index, record in enumerate(records):
            if record.id == file_id:
                updated = record.model_copy(update={"folder": folder, "tags": tags, "note": note})
                records[index] = updated
                return updated
        raise AppError(404, "FILE_NOT_FOUND", "文件不存在", {"file_id": file_id})

    return update_records(settings, update_metadata)


def list_folders(settings: Settings) -> list[str]:
    """返回当前索引中所有非空文件夹名。"""
    return sorted({record.folder for record in load_records(settings) if record.folder is not None})


def list_tags(settings: Settings) -> list[str]:
    """返回当前索引中所有标签名。"""
    return sorted({tag for record in load_records(settings) for tag in record.tags})


def ensure_records_exist(records: list[FileRecord], file_ids: list[str]) -> dict[str, FileRecord]:
    """验证批量请求中的所有 id 都存在，并返回 id 到记录的映射。"""
    records_by_id = {record.id: record for record in records}
    missing_ids = [file_id for file_id in file_ids if file_id not in records_by_id]
    if missing_ids:
        raise AppError(404, "FILE_NOT_FOUND", "文件不存在", {"ids": missing_ids})
    return records_by_id


def batch_move_folder(file_ids: list[str], folder: str | None, settings: Settings) -> BatchUpdateResult:
    """批量移动文件到同一个单层文件夹。"""
    normalized_folder = normalize_optional_text(folder)

    def move_records(records: list[FileRecord]) -> None:
        ensure_records_exist(records, file_ids)
        ids_to_update = set(file_ids)
        for index, record in enumerate(records):
            if record.id in ids_to_update:
                records[index] = record.model_copy(update={"folder": normalized_folder})

    update_records(settings, move_records)
    return BatchUpdateResult(updated=True, ids=file_ids)


def batch_add_tags(file_ids: list[str], tags: list[str], settings: Settings) -> BatchUpdateResult:
    """批量给文件追加标签，不覆盖已有标签。"""
    new_tags = normalize_tags(tags)

    def add_tags(records: list[FileRecord]) -> None:
        ensure_records_exist(records, file_ids)
        ids_to_update = set(file_ids)
        for index, record in enumerate(records):
            if record.id in ids_to_update:
                records[index] = record.model_copy(update={"tags": normalize_tags([*record.tags, *new_tags])})

    update_records(settings, add_tags)
    return BatchUpdateResult(updated=True, ids=file_ids)


def batch_delete_files(file_ids: list[str], settings: Settings) -> BatchDeleteResult:
    """批量删除文件。

    先验证所有 id 都存在，再执行删除，避免只删掉一部分造成调用方困惑。
    """
    def remove_records(records_to_update: list[FileRecord]) -> None:
        records_by_id = ensure_records_exist(records_to_update, file_ids)

        for file_id in file_ids:
            path = safe_file_path(settings, records_by_id[file_id].saved_filename)
            if path.exists():
                path.unlink()

        ids_to_remove = set(file_ids)
        records_to_update[:] = [record for record in records_to_update if record.id not in ids_to_remove]

    update_records(settings, remove_records)
    return BatchDeleteResult(deleted=True, ids=file_ids)
