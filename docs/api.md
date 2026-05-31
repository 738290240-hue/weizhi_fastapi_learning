# API 文档

## 健康检查

```http
GET /api/system/health
```

响应：

```json
{
  "status": "ok",
  "service": "weizhi-fastapi-learning"
}
```

## 上传文件

```http
POST /api/files/upload
Content-Type: multipart/form-data
```

字段：

- `file`：上传文件。

支持类型：

- 文档：`txt`、`md`、`json`、`csv`、`pdf`
- 图片：`png`、`jpg`、`jpeg`、`gif`、`webp`
- 音频：`mp3`、`wav`、`m4a`、`ogg`

成功响应状态码：`201`

默认上传大小限制：`50MB`。超出限制时返回 `413`。

响应字段：

- `id`：文件 id
- `original_filename`：原始文件名
- `saved_filename`：服务端保存文件名
- `file_type`：扩展名
- `asset_type`：素材类型，可能是 `document`、`image`、`audio`
- `size`：文件大小，单位字节
- `uploaded_at`：上传时间
- `preview_url`：预览地址
- `download_url`：下载地址
- `favorite`：是否收藏
- `folder`：文件夹名，未分类时为 `null`
- `tags`：标签数组
- `note`：备注，未填写时为 `null`

## 文件列表

```http
GET /api/files
```

返回文件记录数组，按上传时间倒序排列。

可选查询参数：

- `asset_type=document|image|audio`
- `favorite=true|false`
- `folder=文件夹名`
- `folder=__none__`：只看未分类文件
- `tag=标签名`

示例：

```http
GET /api/files?asset_type=image
GET /api/files?favorite=true
GET /api/files?folder=学习资料
GET /api/files?folder=__none__
GET /api/files?tag=python
```

## 文件夹列表

```http
GET /api/files/folders
```

返回当前文件索引里出现过的非空文件夹名，按名称排序：

```json
["归档", "学习资料"]
```

## 标签列表

```http
GET /api/files/tags
```

返回当前文件索引里出现过的标签名，按名称排序：

```json
["fastapi", "python", "资料"]
```

## 文件预览

```http
GET /api/files/{file_id}/preview
```

文本文件返回前 200KB 内容：

```json
{
  "id": "xxx",
  "file_type": "txt",
  "content": "文本内容",
  "truncated": false
}
```

PDF 第一阶段返回：

```json
{
  "id": "xxx",
  "file_type": "pdf",
  "content": "PDF 文件已上传，可下载查看",
  "truncated": false
}
```

图片和音频第一阶段也不做内容解析，只返回“可下载查看”的提示。

## 文件下载

```http
GET /api/files/{file_id}/download
```

返回文件二进制内容。

## 更新收藏状态

```http
PATCH /api/files/{file_id}/favorite
Content-Type: application/json
```

请求：

```json
{
  "favorite": true
}
```

响应返回更新后的文件记录。

## 更新分类元数据

```http
PATCH /api/files/{file_id}/metadata
Content-Type: application/json
```

请求：

```json
{
  "folder": "学习资料",
  "tags": ["python", "fastapi"],
  "note": "FastAPI 入门资料"
}
```

规则：

- `folder` 为空白字符串时保存为 `null`。
- `tags` 会去掉空白标签并按首次出现顺序去重。
- `note` 为空白字符串时保存为 `null`。

响应返回更新后的文件记录。

## 文件删除

```http
DELETE /api/files/{file_id}
```

响应：

```json
{
  "deleted": true,
  "id": "xxx"
}
```

## 批量删除

```http
DELETE /api/files/batch
Content-Type: application/json
```

请求：

```json
{
  "ids": ["id1", "id2"]
}
```

## 批量移动文件夹

```http
PATCH /api/files/batch/folder
Content-Type: application/json
```

请求：

```json
{
  "ids": ["id1", "id2"],
  "folder": "归档"
}
```

响应：

```json
{
  "updated": true,
  "ids": ["id1", "id2"]
}
```

## 批量添加标签

```http
PATCH /api/files/batch/tags
Content-Type: application/json
```

请求：

```json
{
  "ids": ["id1", "id2"],
  "tags": ["python", "资料"]
}
```

响应：

```json
{
  "updated": true,
  "ids": ["id1", "id2"]
}
```

响应：

```json
{
  "deleted": true,
  "ids": ["id1", "id2"]
}
```

## 错误格式

```json
{
  "error": {
    "code": "UNSUPPORTED_FILE_TYPE",
    "message": "不支持的文件类型",
    "details": {
      "allowed": ["csv", "gif", "jpeg", "jpg", "json", "m4a", "md", "mp3", "ogg", "pdf", "png", "txt", "wav", "webp"]
    }
  }
}
```

超出上传大小限制时：

```json
{
  "error": {
    "code": "FILE_TOO_LARGE",
    "message": "文件超过上传大小限制",
    "details": {
      "max_upload_bytes": 52428800
    }
  }
}
```

索引文件损坏或结构不符合模型时：

```json
{
  "error": {
    "code": "INDEX_CORRUPTED",
    "message": "文件索引损坏",
    "details": {}
  }
}
```
