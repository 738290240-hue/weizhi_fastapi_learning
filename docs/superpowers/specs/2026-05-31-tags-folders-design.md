# 标签与文件夹管理设计

## 目标

在现有 FastAPI 文件素材库上增加轻量分类能力：用户可以给文件设置单层文件夹、多个标签和一条备注，并能按文件夹、标签、收藏和素材类型筛选文件。

这个阶段继续服务学习目标：通过一个小而完整的功能，理解 Pydantic 模型扩展、PATCH 局部更新、查询参数筛选、服务层规则、JSON 持久化和前端状态同步。

## 范围

本阶段实现：

- 每个文件记录新增 `folder`、`tags`、`note` 字段。
- 支持单文件编辑分类信息。
- 支持按 `folder`、`tag`、`asset_type`、`favorite` 查询文件。
- 支持获取当前所有文件夹和标签。
- 支持批量移动到文件夹。
- 支持批量添加标签。
- 页面展示文件夹、标签和备注，并提供编辑入口。
- README、API 文档和学习文档同步更新。

本阶段不实现：

- 多级文件夹树。
- 拖拽排序或拖拽移动。
- 标签颜色管理。
- SQLite 迁移。
- 用户账号或权限系统。

## 架构

沿用当前分层：

- `app/files/models.py` 定义新增字段和请求/响应模型。
- `app/files/router.py` 暴露元数据编辑、文件夹列表、标签列表和批量分类接口。
- `app/files/service.py` 负责字段规范化、记录更新和筛选规则。
- `app/files/storage.py` 继续负责 JSON 索引的加锁读改写。
- `app/web/static/index.html` 使用原生 JavaScript 增加筛选和编辑交互。

暂时继续使用现有 JSON 索引。这个选择让功能重点保持在 FastAPI、模型和服务层上，避免过早引入数据库迁移复杂度。后续做 SQLite 时，可以把本阶段的字段和 API 行为作为迁移目标。

## 数据模型

`FileRecord` 新增字段：

```python
folder: str | None = None
tags: list[str] = Field(default_factory=list)
note: str | None = None
```

字段规则：

- `folder` 是单层文件夹名。空字符串、纯空白字符串统一保存为 `None`。
- `tags` 是标签名列表。空白标签会被丢弃，重复标签会去重。
- `note` 是短备注。空字符串、纯空白字符串统一保存为 `None`。
- 标签和文件夹先不做全局表。它们从文件记录中动态汇总出来。

新增请求模型：

```python
class FileMetadataUpdate(BaseModel):
    folder: str | None = None
    tags: list[str] = Field(default_factory=list)
    note: str | None = None

class BatchMoveRequest(BaseModel):
    ids: list[str] = Field(min_length=1)
    folder: str | None = None

class BatchTagRequest(BaseModel):
    ids: list[str] = Field(min_length=1)
    tags: list[str] = Field(min_length=1)
```

## API

扩展文件列表：

```http
GET /api/files?asset_type=document&favorite=true&folder=学习资料&tag=python
```

筛选规则：

- `asset_type` 保持现有行为。
- `favorite` 保持现有行为。
- `folder` 匹配单个文件夹名。
- `folder=__none__` 表示筛选未分类文件。
- `tag` 匹配包含该标签的文件。

新增编辑接口：

```http
PATCH /api/files/{file_id}/metadata
Content-Type: application/json

{
  "folder": "学习资料",
  "tags": ["python", "fastapi"],
  "note": "FastAPI 入门资料"
}
```

返回更新后的 `FileRecord`。

新增汇总接口：

```http
GET /api/files/folders
GET /api/files/tags
```

返回字符串数组，按名称排序。未分类不作为普通文件夹返回，前端单独显示“未分类”。

新增批量接口：

```http
PATCH /api/files/batch/folder
Content-Type: application/json

{
  "ids": ["id1", "id2"],
  "folder": "归档"
}
```

```http
PATCH /api/files/batch/tags
Content-Type: application/json

{
  "ids": ["id1", "id2"],
  "tags": ["python", "资料"]
}
```

批量接口先验证所有 id 存在，再更新索引，避免部分成功造成页面状态混乱。

## 前端

页面保持单页原生 HTML/CSS/JavaScript：

- 筛选区增加文件夹下拉框、标签下拉框和“清除筛选”按钮。
- 卡片元信息显示文件夹、标签和备注摘要。
- 每张卡片增加“编辑分类”按钮。
- 编辑分类使用浏览器原生 `prompt()` 完成第一版交互：
  - 文件夹输入一个字符串。
  - 标签输入逗号分隔字符串。
  - 备注输入一个字符串。
- 批量操作区增加“批量移动”和“批量加标签”。

使用原生 `prompt()` 是有意取舍：当前阶段重点是 API 和数据流，不把复杂模态框状态作为主要学习负担。后续如果要提升体验，可以再把它替换为自定义弹窗。

## 数据流

单文件编辑流程：

1. 用户点击卡片上的“编辑分类”。
2. 前端收集文件夹、标签和备注。
3. 浏览器发送 `PATCH /api/files/{file_id}/metadata`。
4. 路由层用 Pydantic 请求模型校验 JSON。
5. 服务层规范化字段并在 `update_records()` 中更新目标记录。
6. 存储层加锁、原子写回 `files.json`。
7. 前端重新加载文件列表、文件夹列表和标签列表。

批量加标签流程：

1. 用户勾选多个文件。
2. 前端发送 `PATCH /api/files/batch/tags`。
3. 服务层先检查所有 id 是否存在。
4. 对每个文件合并新标签，去重后保存。
5. 前端清空选择状态并刷新列表。

## 错误处理

沿用 `AppError` 结构化错误：

- 文件不存在：`FILE_NOT_FOUND`，状态码 `404`。
- 批量请求中存在不存在的 id：`FILE_NOT_FOUND`，`details.ids` 返回缺失 id。
- 请求体字段类型错误：FastAPI 默认返回 `422`。
- 索引损坏：`INDEX_CORRUPTED`，状态码 `500`。

文件夹、标签和备注的规范化不作为错误处理。空白输入会被转换为空值或丢弃，这对学习项目更友好，也能减少前端表单负担。

## 测试

新增测试覆盖：

- 上传文件后默认 `folder=None`、`tags=[]`、`note=None`。
- `PATCH /api/files/{file_id}/metadata` 能更新文件夹、标签和备注。
- 空白文件夹和备注会保存为 `None`。
- 标签会去空白和去重。
- `GET /api/files?folder=...` 能筛选指定文件夹。
- `GET /api/files?folder=__none__` 能筛选未分类。
- `GET /api/files?tag=...` 能筛选包含标签的文件。
- `GET /api/files/folders` 返回当前所有文件夹。
- `GET /api/files/tags` 返回当前所有标签。
- 批量移动文件夹会更新多个文件。
- 批量加标签会合并标签而不是覆盖旧标签。
- 批量接口遇到不存在 id 时不更新任何记录。

继续使用临时 storage 目录测试，避免污染真实上传文件。

## 学习文档

新增或更新：

- `docs/api.md`：补充新接口和查询参数。
- `docs/architecture.md`：说明分类字段如何穿过模型、服务层、存储层和前端。
- `docs/learning/05-metadata-tags-folders.md`：解释 PATCH、字段规范化、批量更新、动态汇总标签/文件夹。

## 验收标准

- 所有测试通过。
- 首页可以上传文件、编辑分类、按文件夹筛选、按标签筛选。
- 批量移动和批量加标签可以操作多个文件。
- API 文档与 README 和学习文档一致。
- 不破坏已有上传、预览、下载、收藏、删除、批量删除功能。
