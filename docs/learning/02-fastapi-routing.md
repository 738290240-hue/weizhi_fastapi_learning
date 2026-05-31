# 02 FastAPI 路由组织

FastAPI 支持把路由拆到多个文件里。第一阶段文件接口都放在 `app/files/router.py`：

```python
router = APIRouter(prefix="/api/files", tags=["files"])
```

`prefix="/api/files"` 表示这个 router 里的所有接口都会自动带上 `/api/files` 前缀。

在 `app/main.py` 里通过：

```python
app.include_router(files_router)
```

把文件模块挂到主应用上。这就是 FastAPI 官方推荐的多文件组织方式。

## Depends 是什么

本项目里很多接口都有：

```python
settings: Settings = Depends(get_settings)
```

`Depends` 是 FastAPI 的依赖注入机制。你可以把它理解成：接口运行前，FastAPI 先调用 `get_settings()`，再把结果传给接口函数。

测试里可以替换这个依赖，让每个测试使用自己的临时 `storage` 目录。这比在测试中清理真实目录更安全。

## response_model 是什么

例如：

```python
@router.get("", response_model=list[FileRecord])
```

`response_model` 告诉 FastAPI：这个接口应该返回什么结构。它有三个作用：

1. 自动生成 API 文档。
2. 返回前校验数据结构。
3. 避免不小心把多余字段暴露给前端。
