# MyCursor-skill

用一张参考图设计一整套 Windows 静态鼠标指针，先出预览图确认，再应用到你自己的账户，并支持一键恢复原设置。

指针不是一个小箭头，而是一个**有情绪的形象**：图像比普通指针大、是画面主体，每个状态演一个表情——正常选择保持你上传的原图，忙碌就急躁，禁止就摇头拒绝。

本仓库只存放这一个 Skill：`SKILL.md` + `scripts/` 两个脚本，没有别的工具。

## 它做什么

- 从参考图扩展出一个统一形象，占 256×256 画布约 70%–80%；在 96/128 层上主体约为经典 32px 箭头的 3–4 倍。
- 15 个指针角色各演一个表情：正常选择（原图不动）、帮助（歪头「?」）、后台工作（「…」）、忙碌（汗滴、怒气线）、精确选择（眯眼瞄准）、文本选择（端着 + 细竖梁）、手写（握笔）、禁止（红斜杠摆手）、四向缩放（按方向绷紧）、移动（双臂张开）、备用选择（抬头）、链接选择（招手）。
- 参考图不是人脸时，改用符号和姿态表达（汗滴、问号、省略号、红斜杠、速度线），形象本体不变。
- 输出对比图：32px 实际尺寸 + 96px + 放大细节，浅色/深色背景，标出热点与遮挡区。
- 只有你确认图片并同意应用后，才会把 PNG 转成 `.cur` 并写入当前用户的指针设置（HKCU），不请求管理员权限，不动 `C:\Windows\Cursors`。
- 应用前后都可以恢复：脚本会在 `%LOCALAPPDATA%` 下保存原注册表取值，随时 `restore`。

大图指针最容易出的问题是遮挡和失准，所以 `SKILL.md` 把热点规则写死了：形象从热点向外生长，热点周围约 24px 保持通透或半透明，`IBeam` 的竖梁细到 2–3px，缩放角色的方向脊线必须一眼看出方向。

## 安装

把仓库内容放到 Codex 的 skills 目录，并让文件夹名与 `SKILL.md` 里的 `name` 保持一致（`mycursor-skill`）：

```
git clone https://github.com/LazyStarcat/MyCursor-skill.git "%USERPROFILE%\.codex\skills\mycursor-skill"
```

或直接复制文件夹并重命名为 `mycursor-skill`。之后在新对话里调用 `mycursor-skill`，按提示发参考图。

## 环境要求

- Windows（写注册表、刷新指针依赖 Windows 行为）
- Python 3
- PNG 转 CUR 需要 Pillow：`python -m pip install Pillow`

## 脚本

| 脚本 | 用途 |
| --- | --- |
| `scripts/compose.py` | 把任意尺寸/位置的形象 PNG 归一化到 256 画布，固定热点：`python scripts/compose.py raw/Wait.png theme/Wait.png --anchor 18,22 --fill 0.8`。主体放不下会报错并给出溢出像素 |
| `scripts/png_to_cur.py` | 单张 PNG 画布转多尺寸 32 位静态 `.cur`：`python scripts/png_to_cur.py in.png out.cur --hotspot 18,22 --sizes 32,48,96,128,256`。`--hotspot` 用源画布像素坐标，脚本按每层自动换算；`--size 48` 是单尺寸简写 |
| `scripts/apply_cursors.py` | `apply <绝对路径 manifest.json> --confirmed [--base-size 96]` 应用并备份，同时注册命名方案；`watch <manifest> --confirmed` 常驻守护，指针大小被拖动后自动改回；`status [manifest]` 只读诊断；`restore <备份 json>` 还原（含方案名与基准尺寸） |

**为什么改指针大小会变回默认**：Windows 拖「更改指针大小」时会按新尺寸重造 `%LOCALAPPDATA%\Microsoft\Windows\Cursors\*_eoa.cur` 并改写全部角色值；自定义主题没有注册成命名方案时，它按 Windows Aero 重造。所以脚本做了三层：多层 `.cur`（32–256，任何尺寸都有清晰的层）、注册命名方案 + 写 `CursorBaseSize`、`watch` 每 2 秒比对后自动修复。`status` 里看到角色指向 `_eoa.cur` 就是被重造过。

生成不是一次出 15 张：一张最多 4 个状态（2×2），分 4 批，第一批先定方向；`Arrow` 直接用你上传的原图，落位由 `compose.py` 统一，所以模型把角色画在画面哪个角落都不会影响热点。

`manifest.json` 的键见 `SKILL.md` 的「Standard roles」表，只写你确认过的角色。

## 已验证范围

- 多尺寸 CUR 生成与校验已用合成测试图验证：一次导出 5 层（32/48/96/128/256），每层热点按画布坐标等比换算，Pillow 能正常回读，`apply_cursors.py` 的校验通过，热点越界的坏文件会被拒绝。
- `compose.py` 已验证落位不变性：同一形象分别按「紧贴画布」和「小尺寸偏右下」两种画法生成，归一化后边界框与热点完全一致（掩膜 IoU 0.991）；主体放不下时按溢出像素报错而不是静默裁切。
- 尺寸相关的纯逻辑已单测：方案字符串按 Windows 的 15 个角色固定顺序拼接、漂移检测能分别识别「角色值被改」「基准尺寸变了」「方案名被换」，`layer_sizes` 能读出多层 CUR 的实际层。
- `status` 已在本机实测（只读）：正确报出 `CursorBaseSize=80`、方案名 `Windows Aero`，并把 15 个 `_eoa.cur` 标成「被 Windows 重造」。
- **未验证**：真正应用一套主题、以及 `watch` 的自动修复循环——本机还没有生成过指针素材。`Scheme Source` 的取值依赖 Windows 版本，若某个版本不认，仍靠 `watch` 兜底。
- 尚未用真实参考图生成过 15 个表情的完整主题，也尚未在本机实际应用过。第一次真机应用建议先只做 `Arrow` 和 `Wait` 两个角色，确认大小、遮挡和精度能接受，再补齐整套。
- 指针实际显示大小由 Windows 的指针大小设置决定，系统会挑最接近的层再缩放；部分应用和游戏自绘指针，可能不跟随或直接忽略大图指针。
- 单击、双击的独立视觉特效需要常驻程序，不属于 Windows 静态系统指针，本 Skill 不覆盖。

仓库不包含你的参考图或生成出来的指针主题。

## 许可

当前仓库尚未选择开源许可证。公开仓库允许查看代码；如需授予复制、修改和再发布权限，应再添加适合的许可证。
