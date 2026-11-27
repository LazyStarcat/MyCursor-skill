# MyCursor-skill

用一张参考图设计一整套 Windows 静态鼠标指针，先出预览图确认，再应用到你自己的账户，并支持一键恢复原设置。

本仓库只存放这一个 Skill：`SKILL.md` + `scripts/` 两个脚本，没有别的工具。

## 它做什么

- 从参考图提取一致的视觉语言，生成 Windows 各个指针角色（正常选择、文本选择、链接选择、忙、禁止、四向缩放、移动等）的透明 PNG。
- 输出对比图：浅色/深色背景下的实际尺寸 + 放大细节，每个角色标注热点位置。
- 只有你确认图片并同意应用后，才会把 PNG 转成 `.cur` 并写入当前用户的指针设置（HKCU），不请求管理员权限，不动 `C:\Windows\Cursors`。
- 应用前后都可以恢复：脚本会在 `%LOCALAPPDATA%` 下保存原注册表取值，随时 `restore`。

## 安装

把仓库内容放到 Codex 的 skills 目录，并让文件夹名与 `SKILL.md` 里的 `name` 保持一致（`ai-windows-cursors`）：

```
git clone https://github.com/LazyStarcat/MyCursor-skill.git "%USERPROFILE%\.codex\skills\ai-windows-cursors"
```

或直接复制文件夹并重命名为 `ai-windows-cursors`。之后在新对话里调用 `ai-windows-cursors`，按提示发参考图。

## 环境要求

- Windows（写注册表、刷新指针依赖 Windows 行为）
- Python 3
- PNG 转 CUR 需要 Pillow：`python -m pip install Pillow`

## 脚本

| 脚本 | 用途 |
| --- | --- |
| `scripts/png_to_cur.py` | 单张 PNG 转 32 位静态 `.cur`，需显式指定尺寸和热点：`python scripts/png_to_cur.py in.png out.cur --size 48 --hotspot 0,0` |
| `scripts/apply_cursors.py` | `apply <绝对路径 manifest.json> --confirmed` 应用并备份；`restore <备份 json>` 还原 |

`manifest.json` 的键见 `SKILL.md` 的「Standard roles」表，只写你确认过的角色。

## 已验证范围

- 脚本和转换流程已在本机验证。
- 尚未用参考图生成过完整主题，也尚未在本机实际应用过整套指针；第一次真机应用前建议先只试 `Arrow` 一个角色。
- 单击、双击的独立视觉特效需要常驻程序，不属于 Windows 静态系统指针，本 Skill 不覆盖。

仓库不包含你的参考图或生成出来的指针主题。

## 许可

当前仓库尚未选择开源许可证。公开仓库允许查看代码；如需授予复制、修改和再发布权限，应再添加适合的许可证。
