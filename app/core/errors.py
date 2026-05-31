"""统一错误处理模块。

业务代码抛出 AppError，FastAPI 异常处理器负责把它转换成稳定的 JSON 响应。
"""

from typing import Any

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse


class AppError(Exception):
    """业务错误。

    使用明确的 code 能让前端稳定判断错误类型，而不是解析自然语言。
    """

    def __init__(
        self,
        status_code: int,
        code: str,
        message: str,
        details: dict[str, Any] | None = None,
    ) -> None:
        self.status_code = status_code
        self.code = code
        self.message = message
        self.details = details or {}


def error_payload(code: str, message: str, details: dict[str, Any] | None = None) -> dict[str, Any]:
    """生成统一错误响应体。"""
    return {"error": {"code": code, "message": message, "details": details or {}}}


async def app_error_handler(_request: Request, exc: AppError) -> JSONResponse:
    """把 AppError 转换为 JSONResponse。"""
    return JSONResponse(
        status_code=exc.status_code,
        content=error_payload(exc.code, exc.message, exc.details),
    )


def register_error_handlers(app: FastAPI) -> None:
    """注册应用级错误处理器。"""
    app.add_exception_handler(AppError, app_error_handler)
