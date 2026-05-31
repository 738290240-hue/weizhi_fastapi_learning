# Tags And Folders Management Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add lightweight folder, tag, and note metadata management to the existing FastAPI file asset library.

**Architecture:** Extend `FileRecord` with metadata fields, then add service helpers that normalize metadata and update JSON records through the existing locked `update_records()` path. Keep the single-page frontend in `app/web/static/index.html`, using native controls and `prompt()` to keep the learning surface focused on API/data flow.

**Tech Stack:** Python 3.12, FastAPI, Pydantic v2, pytest, original HTML/CSS/JavaScript.

---

### Task 1: Backend Models And Default Metadata

**Files:**
- Modify: `app/files/models.py`
- Test: `tests/test_files_api.py`

- [ ] **Step 1: Write failing tests**

Add tests asserting new uploads include default metadata fields:

```python
def test_uploaded_file_has_default_metadata_fields(client: TestClient) -> None:
    response = client.post(
        "/api/files/upload",
        files={"file": ("note.txt", b"hello", "text/plain")},
    )

    assert response.status_code == 201
    uploaded = response.json()
    assert uploaded["folder"] is None
    assert uploaded["tags"] == []
    assert uploaded["note"] is None
```

- [ ] **Step 2: Verify red**

Run:

```bash
.venv/bin/pytest tests/test_files_api.py::test_uploaded_file_has_default_metadata_fields -q
```

Expected: fail with missing `folder`, `tags`, or `note`.

- [ ] **Step 3: Implement model fields**

Update `FileRecord`:

```python
folder: str | None = None
tags: list[str] = Field(default_factory=list)
note: str | None = None
```

- [ ] **Step 4: Verify green**

Run:

```bash
.venv/bin/pytest tests/test_files_api.py::test_uploaded_file_has_default_metadata_fields -q
```

Expected: pass.

### Task 2: Single File Metadata Update And Filtering

**Files:**
- Modify: `app/files/models.py`
- Modify: `app/files/service.py`
- Modify: `app/files/router.py`
- Test: `tests/test_files_api.py`

- [ ] **Step 1: Write failing tests**

Add tests for metadata update, normalization, folder filtering, and tag filtering:

```python
def test_update_file_metadata_normalizes_folder_tags_and_note(client: TestClient) -> None:
    uploaded = client.post("/api/files/upload", files={"file": ("a.txt", b"a", "text/plain")}).json()

    response = client.patch(
        f"/api/files/{uploaded['id']}/metadata",
        json={"folder": " 学习资料 ", "tags": [" python ", "", "fastapi", "python"], "note": " 入门 "},
    )

    assert response.status_code == 200
    data = response.json()
    assert data["folder"] == "学习资料"
    assert data["tags"] == ["python", "fastapi"]
    assert data["note"] == "入门"
```

```python
def test_blank_metadata_values_are_stored_as_empty_metadata(client: TestClient) -> None:
    uploaded = client.post("/api/files/upload", files={"file": ("a.txt", b"a", "text/plain")}).json()

    response = client.patch(
        f"/api/files/{uploaded['id']}/metadata",
        json={"folder": "   ", "tags": [" ", ""], "note": ""},
    )

    assert response.status_code == 200
    data = response.json()
    assert data["folder"] is None
    assert data["tags"] == []
    assert data["note"] is None
```

```python
def test_list_files_can_filter_by_folder_and_uncategorized(client: TestClient) -> None:
    first = client.post("/api/files/upload", files={"file": ("a.txt", b"a", "text/plain")}).json()
    second = client.post("/api/files/upload", files={"file": ("b.txt", b"b", "text/plain")}).json()
    client.patch(f"/api/files/{first['id']}/metadata", json={"folder": "学习资料", "tags": [], "note": None})

    folder_response = client.get("/api/files", params={"folder": "学习资料"})
    uncategorized_response = client.get("/api/files", params={"folder": "__none__"})

    assert [item["id"] for item in folder_response.json()] == [first["id"]]
    assert [item["id"] for item in uncategorized_response.json()] == [second["id"]]
```

```python
def test_list_files_can_filter_by_tag(client: TestClient) -> None:
    first = client.post("/api/files/upload", files={"file": ("a.txt", b"a", "text/plain")}).json()
    second = client.post("/api/files/upload", files={"file": ("b.txt", b"b", "text/plain")}).json()
    client.patch(f"/api/files/{first['id']}/metadata", json={"folder": None, "tags": ["python"], "note": None})
    client.patch(f"/api/files/{second['id']}/metadata", json={"folder": None, "tags": ["docs"], "note": None})

    response = client.get("/api/files", params={"tag": "python"})

    assert [item["id"] for item in response.json()] == [first["id"]]
```

- [ ] **Step 2: Verify red**

Run:

```bash
.venv/bin/pytest tests/test_files_api.py::test_update_file_metadata_normalizes_folder_tags_and_note tests/test_files_api.py::test_blank_metadata_values_are_stored_as_empty_metadata tests/test_files_api.py::test_list_files_can_filter_by_folder_and_uncategorized tests/test_files_api.py::test_list_files_can_filter_by_tag -q
```

Expected: fail because routes and request model do not exist.

- [ ] **Step 3: Implement request model and service helpers**

Add `FileMetadataUpdate` in `models.py`; add `normalize_optional_text()`, `normalize_tags()`, and `update_file_metadata()` in `service.py`.

- [ ] **Step 4: Extend list filtering and route**

Update `list_files()` to accept `folder` and `tag`. Add `PATCH /api/files/{file_id}/metadata` to `router.py`.

- [ ] **Step 5: Verify green**

Run the four tests from Step 2. Expected: pass.

### Task 3: Folder And Tag Summary APIs

**Files:**
- Modify: `app/files/service.py`
- Modify: `app/files/router.py`
- Test: `tests/test_files_api.py`

- [ ] **Step 1: Write failing tests**

```python
def test_folder_and_tag_summary_endpoints_return_sorted_values(client: TestClient) -> None:
    first = client.post("/api/files/upload", files={"file": ("a.txt", b"a", "text/plain")}).json()
    second = client.post("/api/files/upload", files={"file": ("b.txt", b"b", "text/plain")}).json()
    client.patch(f"/api/files/{first['id']}/metadata", json={"folder": "B", "tags": ["python", "fastapi"], "note": None})
    client.patch(f"/api/files/{second['id']}/metadata", json={"folder": "A", "tags": ["docs", "python"], "note": None})

    assert client.get("/api/files/folders").json() == ["A", "B"]
    assert client.get("/api/files/tags").json() == ["docs", "fastapi", "python"]
```

- [ ] **Step 2: Verify red**

Run:

```bash
.venv/bin/pytest tests/test_files_api.py::test_folder_and_tag_summary_endpoints_return_sorted_values -q
```

Expected: fail because endpoints do not exist.

- [ ] **Step 3: Implement summary functions and routes**

Add `list_folders(settings)` and `list_tags(settings)` in `service.py`; add `GET /api/files/folders` and `GET /api/files/tags` in `router.py`.

- [ ] **Step 4: Verify green**

Run the test from Step 2. Expected: pass.

### Task 4: Batch Folder And Tag Updates

**Files:**
- Modify: `app/files/models.py`
- Modify: `app/files/service.py`
- Modify: `app/files/router.py`
- Test: `tests/test_files_api.py`

- [ ] **Step 1: Write failing tests**

```python
def test_batch_move_updates_multiple_files(client: TestClient) -> None:
    first = client.post("/api/files/upload", files={"file": ("a.txt", b"a", "text/plain")}).json()
    second = client.post("/api/files/upload", files={"file": ("b.txt", b"b", "text/plain")}).json()

    response = client.patch("/api/files/batch/folder", json={"ids": [first["id"], second["id"]], "folder": "归档"})

    assert response.status_code == 200
    assert response.json() == {"updated": True, "ids": [first["id"], second["id"]]}
    folders = {item["id"]: item["folder"] for item in client.get("/api/files").json()}
    assert folders[first["id"]] == "归档"
    assert folders[second["id"]] == "归档"
```

```python
def test_batch_add_tags_merges_existing_tags(client: TestClient) -> None:
    uploaded = client.post("/api/files/upload", files={"file": ("a.txt", b"a", "text/plain")}).json()
    client.patch(f"/api/files/{uploaded['id']}/metadata", json={"folder": None, "tags": ["python"], "note": None})

    response = client.patch("/api/files/batch/tags", json={"ids": [uploaded["id"]], "tags": ["fastapi", "python"]})

    assert response.status_code == 200
    assert response.json() == {"updated": True, "ids": [uploaded["id"]]}
    assert client.get("/api/files").json()[0]["tags"] == ["python", "fastapi"]
```

```python
def test_batch_metadata_update_is_atomic_when_id_is_missing(client: TestClient) -> None:
    uploaded = client.post("/api/files/upload", files={"file": ("a.txt", b"a", "text/plain")}).json()

    response = client.patch("/api/files/batch/folder", json={"ids": [uploaded["id"], "missing"], "folder": "归档"})

    assert response.status_code == 404
    assert response.json()["error"]["details"] == {"ids": ["missing"]}
    assert client.get("/api/files").json()[0]["folder"] is None
```

- [ ] **Step 2: Verify red**

Run the three tests. Expected: fail because routes do not exist.

- [ ] **Step 3: Implement batch models and services**

Add `BatchMoveRequest`, `BatchTagRequest`, and `BatchUpdateResult`. Add `batch_move_folder()` and `batch_add_tags()` in `service.py`.

- [ ] **Step 4: Add routes and verify green**

Add `PATCH /api/files/batch/folder` and `PATCH /api/files/batch/tags`. Run the three tests. Expected: pass.

### Task 5: Frontend UI And Documentation

**Files:**
- Modify: `app/web/static/index.html`
- Modify: `README.md`
- Modify: `docs/api.md`
- Modify: `docs/architecture.md`
- Create: `docs/learning/05-metadata-tags-folders.md`

- [ ] **Step 1: Update frontend**

Add folder/tag filter controls, metadata display on cards, edit metadata prompt flow, batch move, and batch add tags.

- [ ] **Step 2: Update documentation**

Document the new APIs and explain PATCH, normalization, and dynamic folder/tag summaries.

- [ ] **Step 3: Run full verification**

Run:

```bash
.venv/bin/pytest -q
curl -sS http://127.0.0.1:8021/api/system/health
```

Expected: all tests pass; health endpoint returns `{"status":"ok","service":"weizhi-fastapi-learning"}` if the dev server is running.

### Task 6: Commit And Push

**Files:**
- All changed files

- [ ] **Step 1: Inspect diff**

Run:

```bash
git status -sb
git diff --stat
```

- [ ] **Step 2: Commit**

Run:

```bash
git add app tests docs README.md
git commit -m "feat: add tags and folders management"
```

- [ ] **Step 3: Push**

Run:

```bash
git push -u origin codex/tags-folders-management
```

## Self-Review

- Spec coverage: model fields, metadata update, filters, summary endpoints, batch operations, frontend UI, and docs are all mapped to tasks.
- Placeholder scan: no placeholder work remains; all tasks name concrete files, commands, and expected outcomes.
- Type consistency: `folder`, `tags`, `note`, `FileMetadataUpdate`, `BatchMoveRequest`, `BatchTagRequest`, and `BatchUpdateResult` are used consistently.
