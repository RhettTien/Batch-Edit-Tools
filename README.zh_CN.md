# 批量编辑工具箱

**简体中文** | [English](README.md)

根据词表文件批量添加标签、批量替换或清空字段内容、根据 API 批量添加单词发音。

> **请先备份集合。** 这些工具会一次修改大量笔记。一次批量修改会保存为 Anki
> 的单个撤销步骤，可在撤销菜单中撤销。界面跟随 Anki 的 UI 语言（简体中文或英文）。

## 界面截图（旧版）

> 以下截图来自旧版本。布局和部分文案已经变化：图中的 **All**、**SaveFolder**
> 按钮已被移除，清空字段现在改为勾选项。截图仅作大致参考。

![批量编辑工具对话框](screenshot/white.png)

![批量编辑工具对话框（暗色模式）](screenshot/black.png)

![浏览器菜单入口](screenshot/start.png)

![批量添加标签对话框](screenshot/tag_01.png)

![批量替换文本对话框](screenshot/text_01.png)

![批量添加音频对话框](screenshot/audio_01.png)

## 功能

### 批量添加标签

- 可选按标签筛选笔记，并将指定字段与词表比较。
- 两种模式都使用**精确匹配**（去除首尾空白后比较），搜索 `car` 不会给字段为 `card` 的笔记打标签。
- 要添加的标签必填；已包含该标签的笔记会跳过。
- 词表格式：`.txt`（支持 UTF-8、UTF-16、GB18030；忽略空行）、`.xls`、`.xlsx`（只读取第一个 sheet 的第一列）。
- 同一笔记即使有多张卡片也只处理一次。
- 新标签需要重新打开卡片浏览窗口才能看到。

### 批量替换文本

- 标签名和字段名必填；同一张笔记只处理一次。
- 勾选 **Replace As HTML** 时新内容原样写入；不勾选时纯文本会被 HTML 转义，换行转换为 `<br>`。
- 勾选 **Clear the whole field** 会清空匹配笔记的整个字段。两种模式都会弹出确认框，并保存为单个撤销步骤。
- 缺少字段或更新失败的笔记会跳过，并在结果摘要中列出。

### 批量添加音频

- 读取指定标签笔记源字段中的单词，下载发音并通过 Anki 的媒体管理器写入 `collection.media`，再把 `[sound:文件名]` 追加到目标字段。
- 默认 API：`https://dict.youdao.com/dictvoice?audio=`，发音类型 `0`（美式）或 `1`（英式）。自定义 API 可以使用 http(s) 前缀，或包含 `{word}` / `{type}` 的模板，例如
  `https://example.com/audio/{word}?type={type}`。只支持这两个占位符。
- 下载会检查 HTTP 状态、Content-Type 和音频文件头。已存在的媒体文件会复用，不重复下载。单条失败会跳过并记录，不会中断整批任务。
- 生成的文件名会过滤路径分隔符、`..` 等非法字符。
- 文件始终保存在 Anki 的媒体目录中，不再选择保存文件夹。

## 后台任务、进度与撤销

- 三个功能都在后台线程运行，Anki 界面保持响应。进度窗口会显示进度；关闭进度窗口或按 Esc 会请求取消。
- 取消后会停止任务，已完成的修改仍会保留为一个撤销步骤。
- 任务运行时不能关闭工具窗口；请等待完成，或在进度窗口取消。重复打开会复用已有窗口。

## 安装

需要 Anki 2.1.61 或更高版本（仅桌面端，在 Windows 上测试过），Python 3.9+。

1. 下载 `.ankiaddon` 发布包，或自行构建：`python scripts/build_addon.py`
2. 在 Anki 中打开 工具 → 附加组件 → 从文件安装，选择 `.ankiaddon`。
3. 打开浏览窗口后，在 **工具 → 批量编辑工具** 中使用。

依赖：Anki 自带 `aqt`、Qt（PyQt5/PyQt6）和 Python 环境；若没有 `requests` 需安装（见 `requirements.txt`）。`xlrd_local/` 已随仓库提供，用于解析表格文件。

## 开发

```powershell
python -m unittest discover -s tests -v
python scripts/build_addon.py
```

目录说明：

- `__init__.py`：附加组件入口与浏览菜单
- `logic.py`：纯逻辑工具（词表、搜索转义、替换、文件名、音频 URL）
- `i18n.py`：英文 / 简体中文文案
- `tag_function.py`、`text_function.py`、`audio_function.py`：批量操作
- `task_runner.py`、`anki_compat.py`：后台任务与撤销/媒体兼容
- `dialogs.py`、`tag_ui.py`、`text_ui.py`、`audio_ui.py`：Qt 对话框
- `xlrd_local/`：随仓库附带的 xlrd 子集，用于 `.xls`/`.xlsx`
- `tests/`：单元测试
- `scripts/build_addon.py`：打包脚本

注意：目前测试使用模拟集合，发布前需要在真实 Anki 中验证。

## 许可

Apache License 2.0，见 [LICENSE](LICENSE)。

`xlrd_local/` 是 xlrd 1.2.0 的修改子集（版权归 Stephen John Machin、Lingfo
Pty Ltd 及贡献者所有；部分早期代码版权归 David Giffin 所有），按 BSD 风格许可
分发。完整条款见 [xlrd_local/LICENSE](xlrd_local/LICENSE)；Apache License 2.0
不覆盖该目录的许可。
