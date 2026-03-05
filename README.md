# B站视频评论获取工具 (bilibiliTools)

这是一个基于 Python 的 B 站视频评论抓取工具，支持 WBI 签名验证，可绕过 B 站对未登录用户的评论获取限制。

## 功能特性

- **WBI 签名支持**：自动处理 B 站最新的 WBI 鉴权逻辑，支持获取大量评论。
- **UP主高亮**：自动识别视频 UP 主，其评论在终端中以**淡黄色**显示。
- **置顶识别**：自动识别置顶评论，并以**青色**标记 `[置顶]`。
- **智能对齐**：终端输出时用户名自动截断并处理中文字符对齐，视觉更整洁。
- **导出支持**：支持将评论结果保存为 JSON 文件。

## 快速开始

### 1. 安装依赖

首先确保已安装 `requests` 库：

```bash
pip install -r requirements.txt
```

### 2. 基本运行

直接运行脚本（默认会使用内置的测试视频链接）：

```bash
python3 bilibili_comments.py
```

### 3. 获取指定视频

在命令后直接加上视频链接：

```bash
python3 bilibili_comments.py "https://www.bilibili.com/video/BV1cuPKzjEC1"
```

### 4. 获取多页评论

使用 `--pages` 参数指定获取的页数（每页约 20 条）：

```bash
# 获取前 10 页评论 (约 200 条)
python3 bilibili_comments.py --pages 10
```

### 5. 保存结果到文件

使用 `--output` 参数指定 JSON 文件路径：

```bash
python3 bilibili_comments.py --output my_comments.json
```

---

## 进阶设置 (修改代码)

如果你需要调整排序方式或默认链接，可以修改 [bilibili_comments.py](bilibili_comments.py) 中的相关部分：

### 设置默认视频链接
修改 `main()` 函数中的 `default_url`：
```python
default_url = "你的默认链接"
```

### 设置排序模式 (热度/时间)
在 `get_comments_page_wbi` 函数中修改 `mode` 参数：
- **`mode: 3`**：按热度排序（默认，热门评论在前）。
- **`mode: 2`**：按时间排序（最新评论在前）。

```python
params = {
    "type": 1,
    "oid": oid,
    "pagination_str": pagination_str,
    "ps": page_size,
    "mode": 3, # 在这里修改模式
}
```

## 注意事项
- 请勿短时间内高频请求，以免触发 B 站的 IP 风控。
- 本工具仅供学习研究使用，请遵守 B 站相关开发者规范。
