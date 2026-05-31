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


def test_index_page_contains_metadata_management_controls() -> None:
    """首页应暴露文件夹、标签和批量分类入口。"""
    client = TestClient(app)

    response = client.get("/")

    assert response.status_code == 200
    html = response.text
    assert 'id="folderFilter"' in html
    assert 'id="tagFilter"' in html
    assert 'id="batchMoveButton"' in html
    assert 'id="batchTagButton"' in html
    assert "编辑分类" in html
