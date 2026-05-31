# 01 Python 项目结构

这个项目使用普通 Python 包结构：

```text
app/
  main.py
  core/
  files/
tests/
docs/
```

`app` 是应用代码。只要目录里有 `__init__.py`，Python 就会把它当成包，可以使用 `from app.main import app` 这样的导入方式。

`core` 放通用基础能力，例如配置和错误处理。它不应该知道具体业务细节。

`files` 放文件模块。一个模块里通常会继续拆成：

- `models.py`：数据长什么样
- `router.py`：HTTP 接口怎么暴露
- `service.py`：业务规则是什么
- `storage.py`：数据如何保存

这种拆法的好处是：以后你想换存储方式，比如从 JSON 文件换成 SQLite，主要改 `storage.py`，路由和页面不用跟着大改。

测试放在 `tests` 目录。测试代码不是“附属品”，而是项目的一部分。它描述系统应该怎么工作，也保护你后续重构时不把旧功能改坏。
