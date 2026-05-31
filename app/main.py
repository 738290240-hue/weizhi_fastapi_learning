"""FastAPI 应用入口。

负责创建 app、注册错误处理器、挂载路由，并提供第一阶段的简单文件查看器页面。
"""

from pathlib import Path

from fastapi import Depends, FastAPI
from fastapi.responses import FileResponse

from app.core.config import Settings, get_settings
from app.core.errors import register_error_handlers
from app.files.router import router as files_router


WEB_DIR = Path(__file__).resolve().parent / "web" / "static"


app = FastAPI(title="Weizhi FastAPI Learning")
register_error_handlers(app)
app.include_router(files_router)


@app.get("/api/system/health")
def health(settings: Settings = Depends(get_settings)) -> dict[str, str]:
    """健康检查接口。"""
    return {"status": "ok", "service": settings.app_name}


@app.get("/", include_in_schema=False)
def index_page() -> FileResponse:
    """返回第一阶段的简单文件查看器页面。"""
    return FileResponse(WEB_DIR / "index.html")
