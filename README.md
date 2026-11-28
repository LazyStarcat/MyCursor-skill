# MyCursor-skill

用一张参考图设计一整套 Windows 鼠标指针：**指针本体保持原样，人物挂在它右侧当状态徽标**，每个状态一个表情。先出预览图确认，再应用到你自己的账户，并支持一键恢复默认。

箭头还是你系统里那个箭头，只是旁边多了个会变表情的小人——正常选择是它最平静的脸，忙碌就急躁，禁止就摇头拒绝。这样指针的样式、精度和手感一点没变，人物负责表现状态。

本仓库只存放这一个 Skill：`SKILL.md` + `scripts/` 三个脚本，没有别的工具。

## 它做什么

- 从 `.cur` 读出真实指针（系统内置的 `aero_*.cur`，或你当前方案里的文件），只缩放不改形，热点由脚本反算——指针绝不会被 AI 图替换。
- 人物贴在同一画布的右侧：默认指针占画布 70%，徽标占 40%，间隔 2%，垂直居中。
- 15 个指针角色各演一个表情：正常选择（基准脸）、帮助（歪头「?」）、后台工作（「…」）、忙碌（汗滴、怒气线）、精确选择（眯眼瞄准）、文本选择（抿嘴专注）、手写（握笔）、禁止（红斜杠摆手）、四向缩放（按方向绷紧）、移动（双臂张开）、备用选择（抬头）、链接选择（招手）。
- 人物一致性是硬要求：先冻结一张「平静脸」当基准图，每批生成都带它当参考图，同一批 4 格并排比对，漂移只重画那一格。
- 参考图不是人脸时，改用符号和姿态表达（汗滴、问号、省略号、红斜杠、速度线），人物本体不变。
- 只有你确认图片并同意应用后，才会把 PNG 转成 `.cur` 并写入当前用户的指针设置（HKCU），不请求管理员权限，不动 `C:\Windows\Cursors`。
- 应用前后都能恢复：脚本在 `%LOCALAPPDATA%` 下保存原注册表取值，可 `restore`；也可以一句话 `reset` 回到系统默认指针。

## 安装

把仓库内容放到 Codex 的 skills 目录，并让文件夹名与 `SKILL.md` 里的 `name` 保持一致（`mycursor-skill`）：

```
git clone https://github.com/LazyStarcat/MyCursor-skill.git "%USERPROFILE%\.codex\skills\mycursor-skill"
```

或直接复制文件夹并重命名为 `mycursor-skill`。之后在新对话里调用 `mycursor-skill`，按提示发参考图。

## 环境要求

- Windows（读写注册表、刷新指针依赖 Windows 行为）
- Python 3
- PNG 转 CUR 需要 Pillow：`python -m pip install Pillow`

## 脚本

| 脚本 | 用途 |
| --- | --- |
| `scripts/compose.py` | 把人物 PNG 和真实指针合成到同一画布，并打印最终热点：`python scripts/compose.py raw/Wait.png theme/Wait.png --base-cursor "C:\Windows\Cursors\aero_busy.cur"`。默认把指针按 4% 边距摆放、反算热点，徽标挂右侧；徽标挤不下会报错并给出溢出像素，不会压到指针上 |
| `scripts/png_to_cur.py` | 单张 PNG 画布转多尺寸 32 位静态 `.cur`：`python scripts/png_to_cur.py in.png out.cur --hotspot 10,10 --sizes 32,48,64,96,128,256`。`--hotspot` 用 `compose.py` 报的坐标，脚本按每层自动换算；`--size 48` 是单尺寸简写 |
| `scripts/apply_cursors.py` | `apply <绝对路径 manifest.json> --confirmed` 应用并备份，同时注册命名方案，默认把指针大小设成第 3 档（64px）；`--size-step 1–15` 换档、`--base-size 像素` 直接指定、`--keep-size` 保持原尺寸；`watch <manifest> --confirmed` 常驻守护，指针大小被拖动后自动改回；`status [manifest]` 只读诊断；`restore <备份 json>` 还原；`reset [--reset-size] [--dry-run]` 一句话恢复默认指针 |

### 一句话恢复默认指针

```powershell
python scripts/apply_cursors.py reset
```

它从 `HKLM\SOFTWARE\Microsoft\Windows\CurrentVersion\Control Panel\Cursors\Schemes` 里读「Windows Aero」的真实路径写回 15 个角色（内置方案里 `Crosshair`/`IBeam` 两项是空的，自动补 `cross_r.cur` / `beam_r.cur`），并复位方案名与 `Scheme Source`。指针大小默认保持你现在的大小，要一起回到 32 就加 `--reset-size`；只想看会改什么就加 `--dry-run`。你保存过的其它方案不会被删除，仍可在「鼠标属性 > 指针」里重新选。

### 默认指针大小：第 3 档（64px）

`apply` 默认把指针大小设成 Windows 滑块的**第 3 档 = 64px**（第 1 档 32px，每档 +16px，第 15 档 256px），是默认指针的两倍——徽标约占 25px，正好一眼看到人物。想要脸更清楚就 `--size-step 6`（112px，徽标约 45px）；不想动尺寸就 `--keep-size`。

25px 的徽标只读得出轮廓和粗表情，所以画的时候要按小尺寸设计：粗描边、2–3 个特征、不要细节。`status` 会显示 `64px (slider step 3 of 15)`。

### 抽象搞怪风格（做视频宣传用）

要更出圈、更抽象，把人物换成符号化的怪东西：剪影优先、3–4 色、粗描边、表情只靠眼睛/嘴/一个额外符号，状态之间靠**形状**拉开差距（`Wait` 抖动线、`No` 红叉、`SizeAll` 长出四臂）。`SKILL.md` 的「风格档位」给了提示词骨架和五档风格（抽象史莱姆、表情包疯批、几何怪、复古像素、物件拟人），落地检查是把结果缩到 32px 看还认不认得出来。

**为什么改指针大小会变回默认**：Windows 拖「更改指针大小」时会按新尺寸重造 `%LOCALAPPDATA%\Microsoft\Windows\Cursors\*_eoa.cur` 并改写全部角色值；自定义主题没有注册成命名方案时，它按 Windows Aero 重造。所以脚本做了三层：多层 `.cur`（32–256，任何尺寸都有清晰的层）、注册命名方案 + 写 `CursorBaseSize`、`watch` 每 2 秒比对后自动修复。`status` 里看到角色指向 `_eoa.cur` 就是被重造过；`reset` 是最后的退出通道。

生成不是一次出 15 张：一张最多 4 个状态（2×2），分 4 批，第一批先定方向。`Arrow` 的徽标基本就是你上传的原图，人物位置由 `compose.py` 统一，所以模型把人画在画面哪个角落都不影响热点。

`manifest.json` 的键见 `SKILL.md` 的「Standard roles」表，只写你确认过的角色。

## 已验证范围

- 合成与热点：拿本机 `C:\Windows\Cursors` 里的真实 `.cur` 验证过——指针按边距摆放后热点落在指针图形内部、徽标严格在指针右边缘 + 间隔、垂直方向不越界；指针摆不下（靠近角落）或徽标挤不下时报错而不是静默裁切。
- `.cur` 解码覆盖 32/24/8/4/1 位 DIB：内置的 `aero_arrow.cur`（128 层）与 1/8 位调色板的 `cross_r.cur`（128 层）都能正确解出图形与热点；`.ani` 会被明确拒绝，提示改用静态 `.cur`。
- 内置方案 13 个静态角色在默认参数（`--base-fill 0.7 --fill 0.4`）下全部能放下徽标；最宽的几个（`NWPen`、`SizeWE`、`SizeAll`、`Help`）剩余空间最小，是参数上限的参照。
- 尺寸档位映射已单测：第 1/3/15 档分别为 32/64/256px，`apply` 默认第 3 档，越界档位报错拒绝。
- 多尺寸 CUR 生成与校验已用合成测试图验证：一次导出 5 层（32/48/96/128/256），每层热点按画布坐标等比换算，Pillow 能正常回读，`apply_cursors.py` 的校验通过，热点越界的坏文件会被拒绝。
- 尺寸相关的纯逻辑已单测：方案字符串按 Windows 的 15 个角色固定顺序拼接（与内置 Aero 顺序一致）、漂移检测能分别识别「角色值被改」「基准尺寸变了」「方案名被换」，`layer_sizes` 能读出多层 CUR 的实际层。
- `status` 已在本机实测（只读）：正确报出 `CursorBaseSize`、方案名，并把被 Windows 重造的 `_eoa.cur` 标出来。`reset` 已实测 `--dry-run` 的输出，未在本机执行过真正的写回。
- **未验证**：真正应用一套主题、`watch` 的自动修复循环、`reset` 的实际写回——本机当前用的是自己装的「奶龙指针」方案，没有在你的真实主题上跑过写操作。
- 尚未用真实参考图生成过 15 个表情的完整主题。第一次真机应用建议先只做 `Arrow` 和 `Wait` 两个角色，确认大小、遮挡和精度能接受，再补齐整套。
- 指针被缩到画布 70% 是为了给徽标腾地方，视觉上比默认指针小一号，靠把档位调到 3 档补回来；徽标在第 3 档下约 25px，只能读出轮廓和粗表情。想「脸清楚」就把档位加到 5–6 档。
- 部分应用和游戏自绘指针，可能不跟随或直接忽略大图指针；单击、双击的独立视觉特效需要常驻程序，不属于 Windows 静态系统指针，本 Skill 不覆盖。

仓库不包含你的参考图或生成出来的指针主题。

## 许可

当前仓库尚未选择开源许可证。公开仓库允许查看代码；如需授予复制、修改和再发布权限，应再添加适合的许可证。
