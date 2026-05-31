# 04 Pydantic、服务层和路由层如何协作

第二阶段最值得学习的是：一个功能从 API 请求到业务处理，再到响应返回，中间经过了哪些层。

## Pydantic 模型负责“数据形状”

`app/files/models.py` 里的 `FileRecord` 定义了文件记录长什么样：

```python
class FileRecord(BaseModel):
    id: str
    original_filename: str
    asset_type: AssetType
    favorite: bool = False
```

这不是数据库模型，而是 API 和业务代码共同认可的数据结构。它的好处是：

- 字段类型明确。
- FastAPI 可以自动生成接口文档。
- 测试可以稳定断言返回字段。

第二阶段还加入了 `AssetType` 枚举。枚举能限制素材类型只能是 `document`、`image`、`audio`，避免项目里出现多个相近写法。

## 路由层负责“HTTP 怎么进来”

`app/files/router.py` 负责接收请求：

```python
@router.get("", response_model=list[FileRecord])
def get_files(asset_type: AssetType | None = None, favorite: bool | None = None):
    return list_files(settings, asset_type=asset_type, favorite=favorite)
```

路由层关心的是：

- URL 是什么。
- HTTP 方法是什么。
- 查询参数、请求体怎么接收。
- 响应模型是什么。

路由层不应该直接读写文件，因为那会让 HTTP 细节和业务规则混在一起。

## 服务层负责“业务为什么这样做”

`app/files/service.py` 负责真正的业务规则：

- 上传时根据扩展名判断素材类型。
- 列表时按 `asset_type` 和 `favorite` 筛选。
- 收藏时更新索引里的 `favorite` 字段。
- 批量删除时先检查所有 id 是否存在。

例如 `classify_asset_type()` 是服务层函数，因为“png 属于图片、mp3 属于音频”是业务规则，不是 HTTP 规则。

## 一次收藏请求的完整流程

1. 前端点击“收藏”。
2. 浏览器发送 `PATCH /api/files/{file_id}/favorite`。
3. 路由层用 `FavoriteUpdate` 读取请求体。
4. 路由层调用 `set_favorite()`。
5. 服务层读取索引，更新对应记录，再写回 JSON。
6. 服务层返回更新后的 `FileRecord`。
7. FastAPI 根据 `response_model` 把数据序列化成 JSON。

这就是分层协作的价值：你能清楚知道每段代码负责什么。

## 学习建议

读代码时可以从路由开始，因为路由最接近 API 使用者。看到路由调用服务函数后，再跳到服务层看业务规则。最后再看模型，确认数据结构有哪些字段。

以后功能变复杂时，这种阅读路径仍然适用。
