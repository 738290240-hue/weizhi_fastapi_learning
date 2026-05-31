"""文件 API 的端到端测试。

测试通过 FastAPI TestClient 直接调用应用，不需要真的启动 HTTP 服务。
"""

import asyncio
from concurrent.futures import ThreadPoolExecutor
from io import BytesIO
from pathlib import Path
import threading

import pytest
from fastapi import UploadFile
from fastapi.testclient import TestClient

from app.core.config import Settings, get_settings
from app.core.errors import AppError
from app.files import service as file_service
from app.files.storage import ensure_storage, load_records
from app.main import app


@pytest.fixture()
def client(tmp_path: Path) -> TestClient:
    """为每个测试提供隔离的 storage 目录，避免测试互相污染。"""
    test_settings = Settings(storage_dir=tmp_path / "storage")
    app.dependency_overrides[get_settings] = lambda: test_settings
    try:
        yield TestClient(app)
    finally:
        app.dependency_overrides.clear()


def test_upload_list_preview_download_and_delete_text_file(client: TestClient) -> None:
    """文本文件应支持上传、列表、预览、下载和删除完整流程。"""
    upload_response = client.post(
        "/api/files/upload",
        files={"file": ("note.txt", b"hello fastapi", "text/plain")},
    )
    assert upload_response.status_code == 201
    uploaded = upload_response.json()
    assert uploaded["original_filename"] == "note.txt"
    assert uploaded["file_type"] == "txt"
    assert uploaded["asset_type"] == "document"
    assert uploaded["favorite"] is False
    assert uploaded["folder"] is None
    assert uploaded["tags"] == []
    assert uploaded["note"] is None
    assert uploaded["size"] == len(b"hello fastapi")
    assert uploaded["preview_url"].endswith("/preview")
    assert uploaded["download_url"].endswith("/download")

    list_response = client.get("/api/files")
    assert list_response.status_code == 200
    files = list_response.json()
    assert len(files) == 1
    assert files[0]["id"] == uploaded["id"]

    preview_response = client.get(f"/api/files/{uploaded['id']}/preview")
    assert preview_response.status_code == 200
    assert preview_response.json() == {
        "id": uploaded["id"],
        "file_type": "txt",
        "content": "hello fastapi",
        "truncated": False,
    }

    download_response = client.get(f"/api/files/{uploaded['id']}/download")
    assert download_response.status_code == 200
    assert download_response.content == b"hello fastapi"

    delete_response = client.delete(f"/api/files/{uploaded['id']}")
    assert delete_response.status_code == 200
    assert delete_response.json() == {"deleted": True, "id": uploaded["id"]}
    assert client.get("/api/files").json() == []


def test_uploaded_file_has_default_metadata_fields(client: TestClient) -> None:
    """新上传文件应带有空分类元数据，方便前端稳定展示。"""
    response = client.post(
        "/api/files/upload",
        files={"file": ("note.txt", b"hello", "text/plain")},
    )

    assert response.status_code == 201
    uploaded = response.json()
    assert uploaded["folder"] is None
    assert uploaded["tags"] == []
    assert uploaded["note"] is None


def test_upload_rejects_unsupported_extension(client: TestClient) -> None:
    """不在白名单内的扩展名应被拒绝，并返回结构化错误。"""
    response = client.post(
        "/api/files/upload",
        files={"file": ("danger.exe", b"not allowed", "application/octet-stream")},
    )

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "UNSUPPORTED_FILE_TYPE"


def test_upload_rejects_files_over_configured_size_and_cleans_partial_file(tmp_path: Path) -> None:
    """超过上传大小限制时，应拒绝请求并清理已经写入的临时物理文件。"""
    test_settings = Settings(storage_dir=tmp_path / "storage", max_upload_bytes=5)
    app.dependency_overrides[get_settings] = lambda: test_settings
    try:
        client = TestClient(app)

        response = client.post(
            "/api/files/upload",
            files={"file": ("too-large.txt", b"123456", "text/plain")},
        )

        assert response.status_code == 413
        assert response.json()["error"]["code"] == "FILE_TOO_LARGE"
        assert client.get("/api/files").json() == []
        assert list(test_settings.files_dir.glob("*")) == []
    finally:
        app.dependency_overrides.clear()


def test_failed_index_save_removes_uploaded_physical_file(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """索引保存失败时，应删除刚写入的物理文件，避免产生孤儿文件。"""
    test_settings = Settings(storage_dir=tmp_path / "storage")
    app.dependency_overrides[get_settings] = lambda: test_settings

    def fail_update_records(*_args: object, **_kwargs: object) -> None:
        raise AppError(500, "INDEX_WRITE_FAILED", "索引写入失败")

    monkeypatch.setattr(file_service, "update_records", fail_update_records, raising=False)
    try:
        client = TestClient(app)

        response = client.post(
            "/api/files/upload",
            files={"file": ("note.txt", b"hello", "text/plain")},
        )

        assert response.status_code == 500
        assert response.json()["error"]["code"] == "INDEX_WRITE_FAILED"
        assert list(test_settings.files_dir.glob("*")) == []
    finally:
        app.dependency_overrides.clear()


def test_invalid_index_record_returns_structured_error(tmp_path: Path) -> None:
    """索引 JSON 字段不合法时，也应返回结构化错误，而不是裸 500。"""
    test_settings = Settings(storage_dir=tmp_path / "storage")
    ensure_storage(test_settings)
    test_settings.index_file.write_text('[{"id": "broken"}]', encoding="utf-8")
    app.dependency_overrides[get_settings] = lambda: test_settings
    try:
        client = TestClient(app, raise_server_exceptions=False)

        response = client.get("/api/files")

        assert response.status_code == 500
        assert response.json()["error"]["code"] == "INDEX_CORRUPTED"
    finally:
        app.dependency_overrides.clear()


def test_concurrent_uploads_do_not_overwrite_each_other(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """并发上传时，索引读改写必须是原子的，不能让后写入覆盖先写入。"""
    test_settings = Settings(storage_dir=tmp_path / "storage")
    original_load_records = file_service.load_records
    barrier = threading.Barrier(2)

    def synchronized_load_records(settings: Settings):
        records = original_load_records(settings)
        barrier.wait(timeout=5)
        return records

    monkeypatch.setattr(file_service, "load_records", synchronized_load_records)

    def upload(name: str):
        upload_file = UploadFile(file=BytesIO(name.encode("utf-8")), filename=name)
        return asyncio.run(file_service.save_upload(upload_file, test_settings))

    with ThreadPoolExecutor(max_workers=2) as executor:
        uploaded = list(executor.map(upload, ["a.txt", "b.txt"]))

    stored_ids = {record.id for record in load_records(test_settings)}
    assert stored_ids == {record.id for record in uploaded}


def test_preview_large_text_is_truncated(client: TestClient) -> None:
    """大文本预览只返回前 200KB，避免一次性把大文件塞给前端。"""
    content = b"a" * (200 * 1024 + 10)
    upload_response = client.post(
        "/api/files/upload",
        files={"file": ("large.md", content, "text/markdown")},
    )
    file_id = upload_response.json()["id"]

    preview_response = client.get(f"/api/files/{file_id}/preview")

    assert preview_response.status_code == 200
    data = preview_response.json()
    assert data["truncated"] is True
    assert len(data["content"].encode("utf-8")) == 200 * 1024


def test_pdf_preview_returns_stage_one_message(client: TestClient) -> None:
    """第一阶段 PDF 不做文本抽取，只返回清晰提示。"""
    upload_response = client.post(
        "/api/files/upload",
        files={"file": ("paper.pdf", b"%PDF-1.4", "application/pdf")},
    )
    file_id = upload_response.json()["id"]

    preview_response = client.get(f"/api/files/{file_id}/preview")

    assert preview_response.status_code == 200
    assert preview_response.json() == {
        "id": file_id,
        "file_type": "pdf",
        "content": "PDF 文件已上传，可下载查看",
        "truncated": False,
    }


def test_missing_file_returns_structured_error(client: TestClient) -> None:
    """访问不存在的文件时，前端应得到稳定的错误结构。"""
    response = client.get("/api/files/not-exist/preview")

    assert response.status_code == 404
    assert response.json() == {
        "error": {
            "code": "FILE_NOT_FOUND",
            "message": "文件不存在",
            "details": {"file_id": "not-exist"},
        }
    }


def test_upload_classifies_image_and_audio_assets(client: TestClient) -> None:
    """图片和音频上传后应自动归类，便于素材库筛选。"""
    image_response = client.post(
        "/api/files/upload",
        files={"file": ("cover.png", b"fake image", "image/png")},
    )
    audio_response = client.post(
        "/api/files/upload",
        files={"file": ("voice.mp3", b"fake audio", "audio/mpeg")},
    )

    assert image_response.status_code == 201
    assert image_response.json()["asset_type"] == "image"
    assert audio_response.status_code == 201
    assert audio_response.json()["asset_type"] == "audio"


def test_list_files_can_filter_by_asset_type(client: TestClient) -> None:
    """文件列表应支持全部、文档、图片、音频筛选。"""
    client.post("/api/files/upload", files={"file": ("note.txt", b"text", "text/plain")})
    image = client.post("/api/files/upload", files={"file": ("cover.jpg", b"img", "image/jpeg")}).json()
    client.post("/api/files/upload", files={"file": ("voice.wav", b"audio", "audio/wav")})

    response = client.get("/api/files", params={"asset_type": "image"})

    assert response.status_code == 200
    files = response.json()
    assert [item["id"] for item in files] == [image["id"]]
    assert files[0]["asset_type"] == "image"


def test_favorite_file_and_filter_favorites(client: TestClient) -> None:
    """收藏接口应更新 favorite 字段，并支持只查看收藏素材。"""
    first = client.post("/api/files/upload", files={"file": ("a.txt", b"a", "text/plain")}).json()
    second = client.post("/api/files/upload", files={"file": ("b.txt", b"b", "text/plain")}).json()

    favorite_response = client.patch(
        f"/api/files/{first['id']}/favorite",
        json={"favorite": True},
    )
    assert favorite_response.status_code == 200
    assert favorite_response.json()["favorite"] is True

    favorites_response = client.get("/api/files", params={"favorite": "true"})
    assert favorites_response.status_code == 200
    favorites = favorites_response.json()
    assert [item["id"] for item in favorites] == [first["id"]]
    assert second["id"] not in {item["id"] for item in favorites}


def test_update_file_metadata_normalizes_folder_tags_and_note(client: TestClient) -> None:
    """单文件分类编辑应规范化文件夹、标签和备注。"""
    uploaded = client.post(
        "/api/files/upload",
        files={"file": ("a.txt", b"a", "text/plain")},
    ).json()

    response = client.patch(
        f"/api/files/{uploaded['id']}/metadata",
        json={
            "folder": " 学习资料 ",
            "tags": [" python ", "", "fastapi", "python"],
            "note": " 入门 ",
        },
    )

    assert response.status_code == 200
    data = response.json()
    assert data["folder"] == "学习资料"
    assert data["tags"] == ["python", "fastapi"]
    assert data["note"] == "入门"


def test_blank_metadata_values_are_stored_as_empty_metadata(client: TestClient) -> None:
    """空白文件夹、标签和备注应被清理成空元数据。"""
    uploaded = client.post(
        "/api/files/upload",
        files={"file": ("a.txt", b"a", "text/plain")},
    ).json()

    response = client.patch(
        f"/api/files/{uploaded['id']}/metadata",
        json={"folder": "   ", "tags": [" ", ""], "note": ""},
    )

    assert response.status_code == 200
    data = response.json()
    assert data["folder"] is None
    assert data["tags"] == []
    assert data["note"] is None


def test_list_files_can_filter_by_folder_and_uncategorized(client: TestClient) -> None:
    """文件列表应能按指定文件夹和未分类状态筛选。"""
    first = client.post("/api/files/upload", files={"file": ("a.txt", b"a", "text/plain")}).json()
    second = client.post("/api/files/upload", files={"file": ("b.txt", b"b", "text/plain")}).json()
    client.patch(
        f"/api/files/{first['id']}/metadata",
        json={"folder": "学习资料", "tags": [], "note": None},
    )

    folder_response = client.get("/api/files", params={"folder": "学习资料"})
    uncategorized_response = client.get("/api/files", params={"folder": "__none__"})

    assert folder_response.status_code == 200
    assert uncategorized_response.status_code == 200
    assert [item["id"] for item in folder_response.json()] == [first["id"]]
    assert [item["id"] for item in uncategorized_response.json()] == [second["id"]]


def test_list_files_can_filter_by_tag(client: TestClient) -> None:
    """文件列表应能筛选包含指定标签的文件。"""
    first = client.post("/api/files/upload", files={"file": ("a.txt", b"a", "text/plain")}).json()
    second = client.post("/api/files/upload", files={"file": ("b.txt", b"b", "text/plain")}).json()
    client.patch(
        f"/api/files/{first['id']}/metadata",
        json={"folder": None, "tags": ["python"], "note": None},
    )
    client.patch(
        f"/api/files/{second['id']}/metadata",
        json={"folder": None, "tags": ["docs"], "note": None},
    )

    response = client.get("/api/files", params={"tag": "python"})

    assert response.status_code == 200
    assert [item["id"] for item in response.json()] == [first["id"]]


def test_folder_and_tag_summary_endpoints_return_sorted_values(client: TestClient) -> None:
    """文件夹和标签汇总接口应返回去重后的排序值。"""
    first = client.post("/api/files/upload", files={"file": ("a.txt", b"a", "text/plain")}).json()
    second = client.post("/api/files/upload", files={"file": ("b.txt", b"b", "text/plain")}).json()
    client.patch(
        f"/api/files/{first['id']}/metadata",
        json={"folder": "B", "tags": ["python", "fastapi"], "note": None},
    )
    client.patch(
        f"/api/files/{second['id']}/metadata",
        json={"folder": "A", "tags": ["docs", "python"], "note": None},
    )

    assert client.get("/api/files/folders").json() == ["A", "B"]
    assert client.get("/api/files/tags").json() == ["docs", "fastapi", "python"]


def test_batch_delete_removes_files_and_records(client: TestClient) -> None:
    """批量删除应删除多个物理文件和对应索引记录。"""
    first = client.post("/api/files/upload", files={"file": ("a.txt", b"a", "text/plain")}).json()
    second = client.post("/api/files/upload", files={"file": ("b.txt", b"b", "text/plain")}).json()
    third = client.post("/api/files/upload", files={"file": ("c.txt", b"c", "text/plain")}).json()

    response = client.request(
        "DELETE",
        "/api/files/batch",
        json={"ids": [first["id"], third["id"]]},
    )

    assert response.status_code == 200
    assert response.json() == {"deleted": True, "ids": [first["id"], third["id"]]}
    remaining_ids = {item["id"] for item in client.get("/api/files").json()}
    assert remaining_ids == {second["id"]}


def test_batch_move_updates_multiple_files(client: TestClient) -> None:
    """批量移动应把多个文件更新到同一个文件夹。"""
    first = client.post("/api/files/upload", files={"file": ("a.txt", b"a", "text/plain")}).json()
    second = client.post("/api/files/upload", files={"file": ("b.txt", b"b", "text/plain")}).json()

    response = client.patch(
        "/api/files/batch/folder",
        json={"ids": [first["id"], second["id"]], "folder": "归档"},
    )

    assert response.status_code == 200
    assert response.json() == {"updated": True, "ids": [first["id"], second["id"]]}
    folders = {item["id"]: item["folder"] for item in client.get("/api/files").json()}
    assert folders[first["id"]] == "归档"
    assert folders[second["id"]] == "归档"


def test_batch_add_tags_merges_existing_tags(client: TestClient) -> None:
    """批量加标签应合并旧标签，并保持首次出现顺序。"""
    uploaded = client.post("/api/files/upload", files={"file": ("a.txt", b"a", "text/plain")}).json()
    client.patch(
        f"/api/files/{uploaded['id']}/metadata",
        json={"folder": None, "tags": ["python"], "note": None},
    )

    response = client.patch(
        "/api/files/batch/tags",
        json={"ids": [uploaded["id"]], "tags": ["fastapi", "python"]},
    )

    assert response.status_code == 200
    assert response.json() == {"updated": True, "ids": [uploaded["id"]]}
    assert client.get("/api/files").json()[0]["tags"] == ["python", "fastapi"]


def test_batch_metadata_update_is_atomic_when_id_is_missing(client: TestClient) -> None:
    """批量分类遇到缺失 id 时不应更新任何文件。"""
    uploaded = client.post("/api/files/upload", files={"file": ("a.txt", b"a", "text/plain")}).json()

    response = client.patch(
        "/api/files/batch/folder",
        json={"ids": [uploaded["id"], "missing"], "folder": "归档"},
    )

    assert response.status_code == 404
    assert response.json()["error"]["details"] == {"ids": ["missing"]}
    assert client.get("/api/files").json()[0]["folder"] is None
