"""文件模块的数据模型。

Pydantic 模型负责定义 API 输入输出的数据形状，便于文档生成和测试断言。
"""

from datetime import datetime
from enum import StrEnum

from pydantic import BaseModel, Field


class AssetType(StrEnum):
    """素材类型枚举。

    用枚举限制可选值，避免 API 中出现 image、images、pic 等混乱写法。
    """

    DOCUMENT = "document"
    IMAGE = "image"
    AUDIO = "audio"


class FileRecord(BaseModel):
    """文件元数据记录。"""

    id: str
    original_filename: str
    saved_filename: str
    file_type: str
    asset_type: AssetType = AssetType.DOCUMENT
    size: int
    uploaded_at: datetime
    preview_url: str
    download_url: str
    favorite: bool = False


class FilePreview(BaseModel):
    """文件预览响应。"""

    id: str
    file_type: str
    content: str
    truncated: bool


class DeleteResult(BaseModel):
    """文件删除响应。"""

    deleted: bool
    id: str


class FavoriteUpdate(BaseModel):
    """收藏状态更新请求。"""

    favorite: bool


class BatchDeleteRequest(BaseModel):
    """批量删除请求。"""

    ids: list[str] = Field(min_length=1)


class BatchDeleteResult(BaseModel):
    """批量删除响应。"""

    deleted: bool
    ids: list[str]
