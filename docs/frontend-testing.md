# 前端交互测试说明

第二阶段前端仍使用原生 HTML/CSS/JavaScript。暂时不引入 Playwright，是为了让学习重点留在 FastAPI API、请求响应和服务层拆分上。

## 手动测试步骤

1. 启动服务：

```bash
.venv/bin/uvicorn app.main:app --reload --port 8021
```

2. 打开 http://127.0.0.1:8021/

3. 上传一个文档文件，例如 `note.txt`，确认出现“文档”卡片。

4. 上传一个图片文件，例如 `cover.png`，确认出现“图片”卡片。

5. 上传一个音频文件，例如 `voice.mp3`，确认出现“音频”卡片。

6. 点击顶部筛选按钮：

- “全部”应显示所有素材。
- “文档”只显示文档。
- “图片”只显示图片。
- “音频”只显示音频。

7. 点击任意卡片的“收藏”，确认卡片状态变成“已收藏”；再次点击应变回“未收藏”。

8. 勾选两个素材，点击“批量删除”，确认这两个素材从页面消失。

9. 打开浏览器开发者工具的 Network 面板，观察页面分别调用了：

- `POST /api/files/upload`
- `GET /api/files`
- `PATCH /api/files/{file_id}/favorite`
- `DELETE /api/files/batch`

## 后续自动化方向

第三阶段以后可以引入 Playwright，自动完成上传、点击筛选、收藏和批量删除。到那时前端交互变多，自动化测试的收益会更明显。
