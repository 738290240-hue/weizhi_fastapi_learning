# 未至 FastAPI 学习项目

这是一个从零开始的 Python + FastAPI 学习项目。当前阶段把文件查看器升级为 Weizhi 风格素材库：支持文档、图片、音频分类，收藏标记、批量删除、文件夹、标签和备注。

## 技术栈

- Python 3.12+
- FastAPI
- Uvicorn
- Pydantic v2
- pytest
- FastAPI TestClient
- 原生 HTML/CSS/JavaScript

## 安装

推荐使用 `uv` 创建虚拟环境：

```bash
cd /Users/huangyangguang/Documents/Gemini/weizhi_fastapi_learning
uv venv --python 3.12
uv pip install -e ".[dev]"
```

如果已经激活虚拟环境，也可以使用：

```bash
pip install -e ".[dev]"
```

## 启动

```bash
cd /Users/huangyangguang/Documents/Gemini/weizhi_fastapi_learning
.venv/bin/uvicorn app.main:app --reload --port 8021
```

访问：

- 文件查看器：http://127.0.0.1:8021/
- API 文档：http://127.0.0.1:8021/docs
- 健康检查：http://127.0.0.1:8021/api/system/health

## 测试

```bash
cd /Users/huangyangguang/Documents/Gemini/weizhi_fastapi_learning
.venv/bin/pytest -q
```

## 项目结构

```text
weizhi_fastapi_learning/
  app/
    main.py                 # FastAPI 应用入口
    core/
      config.py             # 应用配置
      errors.py             # 统一错误响应
    files/
      models.py             # 文件 API 的 Pydantic 模型
      router.py             # 文件 API 路由
      service.py            # 文件业务逻辑
      storage.py            # 文件存储和索引读写
    web/
      static/
        index.html          # Weizhi 风格素材库页面
  docs/
    api.md                  # API 说明
    architecture.md         # 架构说明
    learning/               # 教学文档
  storage/
    files/                  # 上传后的物理文件
    index/files.json        # 文件元数据索引
  tests/
    test_health.py
    test_files_api.py
```

## 当前功能

- `GET /api/system/health`：健康检查
- `POST /api/files/upload`：上传文档、图片、音频
- `GET /api/files`：查看文件列表，支持素材类型和收藏筛选
- `GET /api/files/folders`：查看当前所有文件夹
- `GET /api/files/tags`：查看当前所有标签
- `GET /api/files/{file_id}/preview`：预览文本文件，PDF 返回阶段提示
- `GET /api/files/{file_id}/download`：安全下载文件
- `PATCH /api/files/{file_id}/favorite`：更新收藏状态
- `PATCH /api/files/{file_id}/metadata`：更新文件夹、标签和备注
- `DELETE /api/files/{file_id}`：删除文件和索引记录
- `DELETE /api/files/batch`：批量删除文件
- `PATCH /api/files/batch/folder`：批量移动文件夹
- `PATCH /api/files/batch/tags`：批量添加标签
- `GET /`：素材库卡片页面，支持筛选、收藏、分类编辑和批量操作

## 设计重点

- 上传文件使用 `UploadFile`，适合处理浏览器表单上传。
- 保存文件时使用 UUID 生成唯一文件名，避免覆盖和路径注入。
- 服务层根据扩展名生成 `asset_type`，前端据此筛选文档、图片、音频。
- 分类信息使用 `folder`、`tags`、`note` 三个字段，先保持单层文件夹，降低学习复杂度。
- 标签和文件夹不单独建表，而是从文件索引动态汇总，便于理解数据流。
- 下载和预览前进行安全路径解析，防止目录穿越攻击。
- 上传文件有默认 50MB 大小限制，超限时会删除已写入的部分文件。
- JSON 索引更新使用进程内锁和临时文件原子替换，避免并发请求互相覆盖。
- API 错误统一返回结构化 JSON，方便前端处理。
- 测试使用临时目录作为 storage，避免污染真实上传目录。

## 前端交互测试说明

当前阶段暂不引入 Playwright，先用手动测试理解浏览器如何调用 API：

1. 打开 http://127.0.0.1:8021/
2. 分别上传 `.txt`、`.png`、`.mp3` 文件。
3. 点击“文档、图片、音频”筛选，确认卡片列表只显示对应类型。
4. 点击卡片上的“编辑分类”，输入文件夹、标签和备注。
5. 使用文件夹和标签下拉框筛选素材。
6. 勾选多个卡片，分别测试“批量移动”“批量加标签”“批量删除”。
7. 打开 http://127.0.0.1:8021/docs ，对照 API 文档观察请求和响应结构。
