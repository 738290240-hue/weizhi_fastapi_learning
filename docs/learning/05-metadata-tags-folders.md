# 05 分类元数据：文件夹、标签和备注

这一阶段给文件增加了三个业务字段：

```python
folder: str | None
tags: list[str]
note: str | None
```

它们不是“文件内容”，而是帮助用户管理文件的元数据。真实产品里，元数据常常比文件本身更影响体验：能不能快速找到资料，取决于分类和筛选是否顺手。

## 为什么使用 PATCH

`PATCH /api/files/{file_id}/metadata` 表示“更新这个文件的一部分信息”。它和 `PUT` 的区别是：

- `PUT` 更像整体替换资源。
- `PATCH` 更适合局部修改字段。

本项目只修改文件夹、标签和备注，不重新上传文件本体，所以用 `PATCH` 更贴切。

## 为什么要规范化输入

用户输入通常不干净，例如：

```json
{
  "folder": " 学习资料 ",
  "tags": [" python ", "", "fastapi", "python"],
  "note": " 入门 "
}
```

服务层会把它整理成：

```json
{
  "folder": "学习资料",
  "tags": ["python", "fastapi"],
  "note": "入门"
}
```

这一步放在服务层，而不是前端，是因为后端必须保护自己的数据质量。前端可以帮忙整理，但不能被完全信任。

## 为什么标签要保持顺序去重

标签既要去重，也要尽量保留用户输入意图。项目里的 `normalize_tags()` 按首次出现顺序保留标签：

```python
["python", "fastapi", "python"]  # -> ["python", "fastapi"]
```

这比简单转成 `set` 更适合展示，因为 `set` 不表达用户输入顺序。

## 批量更新为什么要先验证

批量移动文件夹时，如果 3 个 id 里有 1 个不存在，有两种处理方式：

1. 先更新存在的 2 个，再告诉用户 1 个失败。
2. 一个都不更新，直接告诉用户有 id 不存在。

项目选择第二种。它更容易理解和测试，也避免页面出现“部分成功”的混乱状态。

## 文件夹和标签为什么不单独建表

这一阶段仍然使用 JSON 索引。文件夹和标签从所有文件记录中动态汇总：

```python
folders = sorted({record.folder for record in records if record.folder is not None})
tags = sorted({tag for record in records for tag in record.tags})
```

这样做的好处是学习成本低：你只需要理解一个索引文件和一个 `FileRecord` 模型。

后续迁移到 SQLite 时，可以再把文件夹和标签拆成独立表。那会是学习数据库建模的好机会。

## 阅读代码的顺序

建议按这个顺序读：

1. `app/files/models.py`：先看字段和请求模型。
2. `app/files/router.py`：再看 API 怎么暴露。
3. `app/files/service.py`：重点看规范化、筛选和批量更新。
4. `tests/test_files_api.py`：最后看测试如何描述预期行为。

这条阅读路径能帮你把“用户点击按钮”到“后端保存数据”的链路串起来。
