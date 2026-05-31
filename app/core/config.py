"""应用配置模块。

本文件集中管理存储路径、允许上传的文件类型等配置，避免把配置散落在业务代码里。
"""

from functools import lru_cache
from pathlib import Path

from pydantic import BaseModel, Field


PROJECT_ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseModel):
    """应用运行配置。

    测试中会覆盖 `storage_dir`，因此这里用 Pydantic 模型保持类型清晰。
    """

    app_name: str = "weizhi-fastapi-learning"
    storage_dir: Path = Field(default=PROJECT_ROOT / "storage")
    allowed_extensions: set[str] = Field(
        default_factory=lambda: {
            "txt",
            "md",
            "json",
            "csv",
            "pdf",
            "png",
            "jpg",
            "jpeg",
            "gif",
            "webp",
            "mp3",
            "wav",
            "m4a",
            "ogg",
        }
    )
    preview_bytes: int = 200 * 1024
    max_upload_bytes: int = 50 * 1024 * 1024

    @property
    def files_dir(self) -> Path:
        """返回物理文件存储目录。"""
        return self.storage_dir / "files"

    @property
    def index_dir(self) -> Path:
        """返回索引文件所在目录。"""
        return self.storage_dir / "index"

    @property
    def index_file(self) -> Path:
        """返回文件元数据 JSON 索引路径。"""
        return self.index_dir / "files.json"


@lru_cache
def get_settings() -> Settings:
    """创建并缓存配置对象。

    FastAPI 的依赖注入可以在测试里替换这个函数，让测试使用临时目录。
    """
    return Settings()
