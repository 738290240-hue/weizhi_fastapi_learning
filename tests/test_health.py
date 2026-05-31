"""健康检查 API 的测试。

这些测试从使用者视角描述接口行为：服务应该告诉调用方自己是否可用。
"""

from fastapi.testclient import TestClient

from app.main import app


def test_health_check_returns_ok() -> None:
    """GET /api/system/health 应返回结构化的健康状态。"""
    client = TestClient(app)

    response = client.get("/api/system/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok", "service": "weizhi-fastapi-learning"}
