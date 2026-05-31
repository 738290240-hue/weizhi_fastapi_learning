"""文件存储和索引读写模块。

这里专门处理磁盘路径和 JSON 索引，让业务服务不用关心底层文件系统细节。
"""

import json
from pathlib import Path
from threading import RLock
from typing import Callable, TypeVar
from uuid import uuid4

from pydantic import ValidationError

from app.core.config import Settings
from app.core.errors import AppError
from app.files.models import FileRecord

T = TypeVar("T")
_lock_registry_guard = RLock()
_index_locks: dict[Path, RLock] = {}


def index_lock(settings: Settings) -> RLock:
    """返回当前索引文件对应的进程内锁。

    JSON 文件没有数据库事务能力，因此读改写必须串行执行，避免并发请求互相覆盖。
    """
    index_path = settings.index_file.resolve()
    with _lock_registry_guard:
        if index_path not in _index_locks:
            _index_locks[index_path] = RLock()
        return _index_locks[index_path]


def ensure_storage(settings: Settings) -> None:
    """确保 storage/files 和 storage/index 目录存在。"""
    settings.files_dir.mkdir(parents=True, exist_ok=True)
    settings.index_dir.mkdir(parents=True, exist_ok=True)
    if not settings.index_file.exists():
        settings.index_file.write_text("[]", encoding="utf-8")


def load_records(settings: Settings) -> list[FileRecord]:
    """从 JSON 索引读取全部文件记录。"""
    with index_lock(settings):
        ensure_storage(settings)
        return read_records_unlocked(settings)


def save_records(settings: Settings, records: list[FileRecord]) -> None:
    """把文件记录写回 JSON 索引。"""
    with index_lock(settings):
        ensure_storage(settings)
        write_records_unlocked(settings, records)


def update_records(settings: Settings, updater: Callable[[list[FileRecord]], T]) -> T:
    """在同一个锁内完成“读取索引、修改记录、写回索引”。

    这个函数相当于 JSON 索引的迷你事务。调用方在 `updater` 中修改 records，
    本函数负责把最终结果原子写回磁盘。
    """
    with index_lock(settings):
        ensure_storage(settings)
        records = read_records_unlocked(settings)
        result = updater(records)
        write_records_unlocked(settings, records)
        return result


def read_records_unlocked(settings: Settings) -> list[FileRecord]:
    """读取索引内容；调用方必须已经持有索引锁。"""
    try:
        raw_records = json.loads(settings.index_file.read_text(encoding="utf-8"))
        if not isinstance(raw_records, list):
            raise ValueError("index root must be a list")
        return [FileRecord.model_validate(item) for item in raw_records]
    except (json.JSONDecodeError, ValidationError, ValueError) as exc:
        raise AppError(500, "INDEX_CORRUPTED", "文件索引损坏", {}) from exc


def write_records_unlocked(settings: Settings, records: list[FileRecord]) -> None:
    """原子写回索引；调用方必须已经持有索引锁。"""
    payload = [record.model_dump(mode="json") for record in records]
    temp_path = settings.index_file.with_name(f"{settings.index_file.name}.{uuid4().hex}.tmp")
    try:
        temp_path.write_text(
            json.dumps(payload, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        temp_path.replace(settings.index_file)
    finally:
        if temp_path.exists():
            temp_path.unlink()


def find_record(settings: Settings, file_id: str) -> FileRecord:
    """按 id 查找文件记录，找不到时抛出结构化业务错误。"""
    for record in load_records(settings):
        if record.id == file_id:
            return record
    raise AppError(
        404,
        "FILE_NOT_FOUND",
        "文件不存在",
        {"file_id": file_id},
    )


def safe_file_path(settings: Settings, saved_filename: str) -> Path:
    """解析安全的物理文件路径。

    `resolve()` 会消除 `..` 和符号链接等路径片段；随后用 `relative_to`
    验证结果仍在 storage/files 内，防止目录穿越读取系统文件。
    """
    base_dir = settings.files_dir.resolve()
    candidate = (base_dir / saved_filename).resolve()
    try:
        candidate.relative_to(base_dir)
    except ValueError as exc:
        raise AppError(400, "INVALID_FILE_PATH", "文件路径非法", {}) from exc
    return candidate
