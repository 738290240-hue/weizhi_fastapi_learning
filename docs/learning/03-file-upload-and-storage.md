# 03 文件上传与安全存储

FastAPI 处理上传文件时常用 `UploadFile`：

```python
async def upload_file(file: UploadFile):
    ...
```

`UploadFile` 适合文件上传，因为它不要求你一开始就把整个文件全部放进内存。第一阶段实现里按块读取文件：

```python
while chunk := await file.read(1024 * 1024):
    output.write(chunk)
```

这样大文件上传时更稳。

项目还配置了默认 50MB 上传上限。服务层每读到一个块就累加大小，一旦超过 `max_upload_bytes` 就返回 `FILE_TOO_LARGE`，并删除已经写入磁盘的部分文件。

## 为什么不用原始文件名保存

用户上传的文件名不可信。它可能重名，也可能包含奇怪路径。项目里只保留原始文件名用于展示，真正保存时使用 UUID：

```text
550e8400e29b41d4a716446655440000.txt
```

这样可以避免覆盖已有文件，也减少路径注入风险。

## 什么是目录穿越攻击

如果后端直接拼接用户传来的路径，攻击者可能构造：

```text
../../../../etc/passwd
```

这类路径试图访问存储目录外的系统文件。

本项目的 `safe_file_path()` 会先调用 `resolve()` 得到真实绝对路径，再检查它是否仍然位于 `storage/files` 内：

```python
candidate.relative_to(base_dir)
```

如果不在允许目录内，就拒绝请求。

## 为什么写索引要加锁和原子替换

当前项目用 JSON 文件保存索引，简单好懂，但 JSON 文件不像数据库一样自带事务。两个上传请求如果同时执行“读取旧索引、追加记录、写回索引”，后写入的请求可能覆盖先写入的记录。

项目用 `update_records()` 把读改写放在同一个进程内锁里：

```python
with index_lock(settings):
    records = read_records_unlocked(settings)
    result = updater(records)
    write_records_unlocked(settings, records)
```

写回时也不是直接覆盖 `files.json`，而是先写临时文件，再用 `replace()` 替换正式索引。这样即使写入中途出错，也更不容易留下半截 JSON。

## 为什么预览只读 200KB

预览是给页面快速查看用的，不适合一次性返回超大文件。第一阶段只读取前 200KB，并通过 `truncated` 告诉前端内容是否被截断。

这个设计让接口响应更快，也保护浏览器页面不被大文件拖慢。
