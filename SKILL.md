---
name: mycursor-skill
description: Keep the user's real Windows pointer untouched and attach an image-first character badge to its right, where each pointer state shows its own expression. Preview for approval, then apply, keep it across pointer-size changes, or reset to the default scheme. Use for requests to build a companion-style Windows cursor theme from a reference image.
---

# MyCursor-skill

指针本体保持原样，人物只挂在它右侧当「状态徽标」。正常选择是人物最平静的一张脸，忙碌是急躁，禁止是摇头拒绝——用户看的是旁边那个人物，而不是被换掉的箭头。

## 三条硬规则

1. **指针本体不动。** 每个状态的画面 = 原始 `.cur`（系统内置或用户当前方案里的那个文件）+ 右侧人物徽标。指针只缩放、不改形，热点由脚本从 `.cur` 反算，绝不重画箭头、绝不用 AI 图替代指针。
2. **一张图一套人物。** 15 个状态共用同一人物：同一脸型、同一配色、同一比例、同一光；只有表情和道具变。`Arrow` 是零表情的基准档。
3. **徽标只挂在右侧。** 位置由脚本算：指针图形右边缘 + 间隔，垂直居中于指针。不覆盖指针、不越界、不压热点。

## Workflow

1. 没有参考图就先要一张。只问影响结果的问题。说明 Windows 指针角色是状态（文本、链接、移动、缩放、忙），单击/双击特效需要常驻程序，不在本 Skill 范围。
2. 定人物与基准图：定一个能表达表情的形象（人脸、动物、拟人物体都行），先画一张「平静脸」当基准，后面所有状态都以它为参考。
3. 分批生成，**一张不超过 4 个状态**（见「批量生成策略」）。第一批先给方向，方向错了只损失一张。
4. 合成：`python scripts/compose.py <badge.png> <out.png> --base-cursor <该角色的原始 .cur>`。脚本把指针按边距摆好、把徽标挂到右侧，并打印 `hotspot x,y`——这个值必须原样传给下一步。
5. 出验收图：每个角色给 32px 实际尺寸、96px、放大细节；浅底深底各一版；标出热点。等用户确认。**图片确认不等于同意应用**。
6. 导出：`python scripts/png_to_cur.py <out.png> <out.cur> --hotspot <compose 报的 hotspot> --sizes 32,48,64,96,128,256`。需要 Pillow（`python -m pip install Pillow`）。
7. 应用：`python scripts/apply_cursors.py apply <绝对 manifest.json 路径> --confirmed`，只在用户明确同意后执行。默认把指针大小设成第 3 档（64px）——徽标要看得清，就比默认指针大一档，这也是本 Skill 的默认观感；不想动用户尺寸加 `--keep-size`，要用别的档位加 `--size-step N`（1–15）或 `--base-size 像素`。报告备份路径。
8. 守护：`python scripts/apply_cursors.py watch <manifest> --confirmed`，用户拖指针大小后主题被顶掉时自动改回来。
9. 诊断：`python scripts/apply_cursors.py status [manifest]`，只读，标出被 Windows 重造过的 `_eoa.cur`。
10. 恢复：`restore <备份 json>` 回到应用前；`reset` 一句话回到系统内置方案（见下）。

## 布局与热点

- 指针按 `--margin`（默认画布 4%）摆在左上，脚本按 `.cur` 自带热点反推出最终热点坐标。**不要手填锚点**，中心热点的角色（`No`、`SizeAll`、`IBeam`）会被算错并裁掉图形。
- 徽标贴在指针图形的右边缘外侧，间隔默认画布 2%，垂直居中；垂直方向允许轻微夹取，保证不出画布。水平方向不夹取——挤不下就报错，让你调参数，而不是偷偷压到指针上。
- 默认 `--base-fill 0.7 --fill 0.4`。宽指针（`NWPen`、`SizeWE`、`SizeAll`、`Help`）右侧空间更小，塞不下就整体降 `--fill`，或只对这几个角色把 `--base-fill` 降到 0.6。
- 指针被缩到画布的 70%，是为了给徽标腾地方；视觉上指针仍比默认小一号。要「一样大」，就把 `CursorBaseSize` 调大一档（例如 96），两者一起放大。

## 状态与表情

| 角色 | 徽标表情 | 道具 / 构图 |
| --- | --- | --- |
| Arrow | 平静，基准脸 | 无。整套的基准，不要加东西 |
| Help | 睁大眼、歪头 | 头顶「?」 |
| AppStarting | 半眯眼、若有所思 | 「…」气泡或小齿轮 |
| Wait | 皱眉、张嘴催促 | 汗滴、怒气线 |
| Crosshair | 眯眼瞄准 | 准星符号 |
| IBeam | 抿嘴、专注 | 竖直细线或笔尖 |
| NWPen | 俏皮、嘴歪 | 握笔 |
| No | 摇头、抬手拒绝 | 红斜杠或摆手 |
| SizeNS / SizeWE | 咬牙用力 | 身体被纵向 / 横向拉扯 |
| SizeNWSE / SizeNESW | 咬牙绷紧 | 朝对应斜向拉扯 |
| SizeAll | 抱起、鼓劲 | 双臂张开 |
| UpArrow | 微笑、抬头 | 向上箭头 |
| Hand | 友好招手 | 抬手指向 |

情绪按「静止 → 轻微等待 → 急躁 → 拒绝」递进，`Arrow` 必须零表情，`Wait` 是整套里最强的一张。

## 参考图不是人脸

物体、logo、动物侧影都可以。没有脸就用姿态和符号表达状态，人物本体不变：汗滴 + 怒气符号 = 急躁；「?」「…」= 疑惑 / 等待；红斜杠、摆手 = 拒绝；速度线、倾斜、拉伸 = 用力 / 移动。核心识别特征（主色、轮廓、标志性部件）全程不动，否则 15 个状态会变成 15 个角色。

## 人物一致性（硬要求）

一致性比好看更重要，按这个顺序做：

1. 先把「平静脸」基准图冻结成一个文件，之后每一批都把它作为参考图（image reference / img2img）一起喂给生图模型。
2. prompt 只写这一批的表情差异，不重新描述人物长相；描述越长，跑偏越多。
3. 同一批 4 格并排对比，重点看：脸型轮廓、五官间距、主色、发型/耳朵/花纹、身体比例。
4. 验收图里放一张「基准 vs 本批」的并排图，肉眼能看出漂移就打回。
5. 漂移只重画那一格或那一批，不重做整套。服装、背景、光影一律不要变。

## 风格档位：抽象搞怪

默认是「正常角色 + 明显表情」。用户想要更抽象、更适合短视频出圈的观感时，人物要往符号化的怪东西上靠——规则不变，但约束收紧，因为这个徽标最终只有 25px 左右：

- **剪影优先**：小尺寸认得出靠轮廓，不靠细节。一个实心团块 + 2–3 个识别特征（呆毛、触角、歪角、一只独眼）。
- **3–4 色封顶、粗描边**（徽标高度的 6%–10%），纯透明背景；渐变、噪点、细线、发丝级细节一律不要，缩到 25px 会糊成一团。
- **表情只用三样**：眼睛形状、嘴巴角度、额外符号（汗滴、闪电、问号、×、速度线）。
- **状态靠形状拉开差距**，不只靠脸：`Wait` 抖动线、`No` 红叉、`SizeAll` 长出四臂、`Move` 带箭头、`Help` 头顶「?」。
- 越搞怪越要守住人物识别点，否则 15 个状态会变成 15 个不同的怪东西。

提示词骨架（每批 2×2，永远带基准脸当参考图）：

```
参考图里的角色，保持完全相同的造型、配色、比例和描边粗细，只改表情和姿态。
同一角色在一张 2×2 网格里画 4 个状态，每格只放一个角色，居中，
纯透明背景，粗描边，无文字、无数字、无网格线、无背景、无阴影。
{风格描述}。{本批 4 个表情}
```

`{风格描述}` 五档，按用户口味挑一档，别混用：

| 档位 | 一句话风格描述 | 适用 |
| --- | --- | --- |
| 抽象史莱姆 | 一坨不规则半透明糖果色史莱姆，边缘抖动，两只不对称圆眼 | 最百搭，什么状态都不违和 |
| 表情包疯批 | 粗糙马克笔手绘圆脸，线条抖动，五官略微错位，黑白加一色荧光 | 短视频出圈、梗图感最强 |
| 几何怪 | 由 2–3 个圆角几何体拼成的无定形小人，纯色块 + 粗黑描边 | 缩到 25px 仍然清楚 |
| 复古像素 | 8-bit 限色像素风，块状阴影，硬边无抗锯齿 | 游戏/科技感 |
| 物件拟人 | 一颗鸡蛋/计算器/拖鞋长出小眼睛和小手 | 反差萌，单个角色最抓眼 |

落地检查：把合成结果缩到 32px 看三件事——轮廓认得出来、表情方向对、和基准脸还是同一个角色。任一不成立就重画，不要靠加细节救。

## 批量生成策略

15 个角色里 `Arrow` 的徽标就是基准图（通常直接复用用户参考图），需要新画的只有 14 个。**不要一次生成全部，也不要一次铺成 12/15 格大图。**

- 一次一张，每张最多 4 个状态（2×2）。生成分辨率 ≥1024，每格 ≥512px，压到 256 画布还有余量。
- 模型最弱的是「数量与一一对应」：格子越多越容易漏格、两个状态共用一个表情、或者画成 15 个不同角色。
- 第一批用「基准 + `Wait` + `No` + `IBeam`」，情绪跨度最大，方向对错一次看得出。
- 某一格不合格只重画那一格。整张 12/15 格的图里崩一格就整张作废。
- 不要让模型画网格线、序号、文字标签，会串进图里也干扰裁切。

## 导出与尺寸

- 顺序固定：生图 → `compose.py`（指针 + 徽标，出 `hotspot`）→ `png_to_cur.py`（多层 `.cur`）。
- 单层最大 256，`--sizes` 按需给；多层让 Windows 在任何指针大小下都挑到清晰的一层。
- 每层都是 32 位 RGBA DIB，脚本不写 PNG 压缩层；不要改后缀冒充 `.cur`。
- 默认应用时把指针大小设成**第 3 档 = 64px**（Windows 滑块 1–15 档，第 1 档 32px，每档 +16px，第 15 档 256px）。这一档比默认指针大一倍，徽标约占 25px，正是「一眼看到人物」的起点。
- 25px 的徽标只能读出**轮廓和粗表情**，所以设计要按小尺寸画：粗描边、2–3 个特征、不要细节。想要脸清楚，让用户把档位加到 5–6 档（96–112px），徽标约 38–45px。

## 指针大小与主题丢失

Windows 的「更改指针大小」会按新尺寸重造 `%LOCALAPPDATA%\Microsoft\Windows\Cursors\<role>_eoa.cur` 并改写全部角色值；主题没注册成命名方案时，它按 Windows Aero 重造——用户看到的就是「拖一下大小，指针全变回默认」。

三层一起做：

1. **多层导出**：任何尺寸都有对应层，形象真的跟着变大，不是重新生成一套小图。
2. **注册命名方案**：`apply` 写入 `HKCU\Control Panel\Cursors\Schemes`，设 `Scheme Source = 2`（与内置 Aero 及第三方方案一致）。`--no-scheme` 可关。
3. **守护**：`watch` 每 2 秒比对角色值与基准尺寸，被改写就重写回来并 reload；`repair` 不动用户的尺寸，只把主题按新尺寸放回去。

排查顺序：`status`。角色指向 `_eoa.cur` = 被重造过，`apply` 或等 `watch` 修。

## 恢复默认指针（一句话）

```bash
python scripts/apply_cursors.py reset
```

从 `HKLM` 的内置方案表读「Windows Aero」的真实路径写回 15 个角色（内置方案里 `Crosshair`/`IBeam` 是空的，自动补 `cross_r.cur` / `beam_r.cur`），并把方案名和 `Scheme Source` 复位。指针大小默认保持不动，要一起回到默认的第 1 档（32px）加 `--reset-size`；先看效果加 `--dry-run`。用户保存过的其它方案不会被删，仍可在「鼠标属性 > 指针」里重新选择。

## Standard roles

用下面这些 manifest 键，不要自创。某个角色没有确认过的设计就留空，绝不把普通箭头静默套到所有角色上。`SizeAll` 对应 Windows 的移动角色。

| Registry key | User-facing role |
| --- | --- |
| Arrow | Normal select |
| Help | Help select |
| AppStarting | Working in background |
| Wait | Busy |
| Crosshair | Precision select |
| IBeam | Text select |
| NWPen | Handwriting |
| No | Unavailable |
| SizeNS | Vertical resize |
| SizeWE | Horizontal resize |
| SizeNWSE | Diagonal resize 1 |
| SizeNESW | Diagonal resize 2 |
| SizeAll | Move |
| UpArrow | Alternate select |
| Hand | Link select |

示例 `manifest.json`（只写确认过的角色和实际生成的文件名）：

```json
{
  "name": "Reference-inspired cursors",
  "roles": {
    "Arrow": "Arrow.cur",
    "IBeam": "IBeam.cur",
    "Hand": "Hand.cur",
    "SizeAll": "SizeAll.cur"
  }
}
```

## Application boundary

绝不凭假设应用预览图、未确认的改稿或不完整的主题。应用前检查实际的 manifest 与指针文件，确认当前 Windows 用户。只写 HKCU，不要管理员权限，不要写 `C:\Windows\Cursors`。如果策略阻止改注册表，说明原因，并把确认过的 `.cur` 交给用户走「鼠标属性 > 指针」手动选择。
