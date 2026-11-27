# AI Made Tools

这里收纳 AI 辅助制作的可复用小工具，包括 Codex Skills、MCP 集成和独立脚本。每个项目放在自己的目录，并说明用途、运行条件和已验证范围。

## 已收录

| 项目 | 用途 | 状态 |
| --- | --- | --- |
| [AI Windows Cursors](skills/ai-windows-cursors/SKILL.md) | 根据参考图设计静态 Windows 鼠标指针，经预览确认后应用，并可恢复原设置 | Skill 和转换工具已验证；尚未使用参考图生成完整主题，也未在本机实际应用 |

## 目录约定

- `skills/`：Codex Skills。
- `mcps/`：今后的 MCP 集成或服务。
- `tools/`：今后的独立小工具。

目录会随实际项目增加。当前仓库只包含已经制作的鼠标指针 Skill。

## 使用 AI Windows Cursors

把 `skills/ai-windows-cursors` 文件夹复制到 Codex 的 Skills 目录后，在新对话中调用 `ai-windows-cursors`，按提示发送参考图。Skill 会先展示静态指针预览；只有确认图片并同意应用后才修改当前用户的 Windows 指针设置。

运行脚本需要 Windows 和 Python；PNG 转 CUR 还需要 Pillow。仓库不包含用户的参考图或生成的指针主题。单击、双击的独立视觉特效不属于 Windows 静态系统指针用途。

## 许可

当前仓库尚未选择开源许可证。公开仓库允许查看代码；如需授予复制、修改和再发布权限，应再添加适合的许可证。

