# 架构说明

项目采用“入口层、路由层、服务层、存储层、模型层”的简单分层结构。这样做的目的不是把项目变复杂，而是让每个文件只负责一类事情。

## 分层职责

`app/main.py` 是应用入口，负责创建 FastAPI 实例、注册错误处理器、挂载路由，并返回首页。

`app/files/router.py` 是 HTTP 路由层。它只处理请求参数、响应模型和状态码，不直接写文件。

`app/files/service.py` 是业务层。上传、预览、下载、删除、素材分类、收藏更新和批量删除这些规则都放在这里。

`app/files/storage.py` 是存储层。它负责创建目录、读写 `files.json`、解析安全路径，并用锁保护 JSON 索引的读改写。

`app/files/models.py` 是数据模型层。它用 Pydantic 定义 API 返回结构，让接口文档和测试都更稳定。

## 数据流

上传文件时，浏览器把文件提交给 `POST /api/files/upload`。路由收到 `UploadFile` 后交给服务层。服务层生成 UUID 文件名，根据扩展名判断 `asset_type`，把文件写入 `storage/files`，再把元数据写入 `storage/index/files.json`。如果文件超过大小限制，或者索引写入失败，服务层会删除刚写入的物理文件，避免留下页面看不到的孤儿文件。

预览、下载、删除都先通过文件 id 查找索引记录，再根据保存文件名解析真实路径。真实路径必须位于 `storage/files` 内，否则请求会被拒绝。

JSON 索引没有数据库事务能力，所以项目用 `update_records()` 把“读取索引、修改记录、写回索引”放在同一个锁里执行。写回时先写临时文件，再用 `replace()` 原子替换正式索引，降低写入中断导致索引损坏的风险。

## 第二阶段扩展

第二阶段没有重写第一阶段代码，而是在已有边界上扩展：

- `FileRecord` 增加 `asset_type` 和 `favorite` 字段。
- `list_files()` 增加筛选参数，路由层把查询参数传给服务层。
- `set_favorite()` 只负责更新收藏状态，不关心 HTTP 请求细节。
- `batch_delete_files()` 先验证所有 id 都存在，再删除文件和索引，避免只删一部分。
- 前端从表格升级为卡片视图，但仍然通过同一套 API 与后端通信。

## 错误处理

业务错误统一抛出 `AppError`。FastAPI 的异常处理器会把它转换成：

```json
{
  "error": {
    "code": "FILE_NOT_FOUND",
    "message": "文件不存在",
    "details": {}
  }
}
```

这种结构比只返回字符串更适合前端判断错误类型。
