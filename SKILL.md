---
name: mycursor-skill
description: Turn a user's reference image into a coordinated set of large, image-first Windows mouse cursors where every pointer state shows its own expression, preview them for approval, then apply or restore the current user's pointer settings. Use for requests to build a character-style Windows cursor theme from an image.
---

# MyCursor-skill

把参考图扩展成一个「有情绪的形象」，而不是一把小箭头。图像本身就是主体：比普通指针大、占满画面；每个状态演一个表情；正常选择永远保持用户上传的原图。

## 三条硬规则

1. **图像优先。** 画布 256×256，形象占画布约 70%–80%；在 96/128 层上主体约为经典 32px 箭头的 3–4 倍。指针的「箭头感」由热点位置和小尖端提供，不靠缩小图像。
2. **一态一表情。** `Arrow` 原图零改动，作为整套的基准形象；其余状态在同一形象上改表情、加道具。轮廓、配色、光照、朝向、体型比例全程一致，只让情绪和姿态变。
3. **只有热点是点击点。** 形象从热点向外生长，热点周围留空，绝不用主体压住用户要点的东西。大图指针最容易死在这一条。

## Workflow

1. 用户没给参考图就先要一张。只问影响结果的问题。说明 Windows 指针角色是状态（文本、链接、移动、缩放、忙），单击/双击特效需要常驻程序，不在本 Skill 范围。
2. 定形象与热点：选好形象本体在画布里的位置和朝向，把热点落在形象的尖端或指向点上（见下节）。这一步定死之后再画 15 张，否则后面每一张都要重调。
3. 分批生成，**一张不超过 4 个状态**（见「批量生成策略」）。先把第一批（基准形象 + 3 个情绪跨度最大的状态）拿给用户看方向，方向对了再补其余批次。
4. 落位归一化：模型只负责形象和表情，不管画布坐标。每张产出用 `scripts/compose.py` 按固定锚点放进 256 画布，热点因此逐张一致。
5. 出验收图：每个角色给 32px 实际尺寸、96px、以及放大细节；浅底和深底各一版；标出热点十字和主体覆盖区。等用户确认或提出修改。**图片确认不等于同意应用**，应用前单独确认。
6. 导出：`python scripts/png_to_cur.py <png> <out.cur> --hotspot x,y --sizes 32,48,64,96,128,256`。`--hotspot` 用源画布像素坐标，脚本按每层自动换算。需要 Pillow（`python -m pip install Pillow`）。
7. 应用：`python scripts/apply_cursors.py apply <绝对 manifest.json 路径> --confirmed`，只在用户明确同意后执行。报告备份路径。要连尺寸一起定就加 `--base-size 96`（写 `CursorBaseSize`）。
8. 守护：`python scripts/apply_cursors.py watch <manifest> --confirmed`，Windows 在用户拖动指针大小后会把主题顶掉，这个循环负责改回来。不想常驻，就每次改完尺寸再 `apply` 一次。
9. 诊断：`python scripts/apply_cursors.py status [manifest]` 只读，打印当前方案名、基准尺寸、每个角色指向哪个文件，并标出被 Windows 重造过的 `_eoa.cur`。
10. 需要时 `python scripts/apply_cursors.py restore <备份 json>` 还原（会一并还原方案名和基准尺寸）。主题生效期间不要删指针文件。

## 批量生成策略

15 个角色里 `Arrow` 直接用用户上传的原图（只做落位归一化），需要生成的只有 14 个。**不要一次生成全部，也不要一次 12 个铺成一张大网格。**

- 一次一张，每张最多 4 个状态（2×2 网格）。生成分辨率 ≥1024，让每格 ≥512px，压到 256 画布还有余量；4×4 的大图每格只剩 256px，正好卡在下限。
- 模型最弱的是「数量与一一对应」：格子越多，越容易漏画、两个状态共用一个表情、或者把 15 个画成 15 个不同角色。4 格还能一眼扫完并逐格比对。
- 第一批用「基准形象 + `Wait`（最急躁）+ `No`（最拒绝）+ `IBeam`（最收敛）」四格，情绪跨度最大，方向对错一次就看得出来。方向不对只损失一张。
- 之后每一批都把基准形象图作为参考图（image reference / img2img）一起喂进去，prompt 里只写这一批的表情差异；不要靠文字描述去重建角色。
- 某一格不合格，只重画那一格或那一批，不要重做整套。整张 12/15 格的图里只要有一格崩，整张都得作废。
- 生图时不要让它画网格线、序号、文字标签——会串进图里，也会干扰裁切。标签由验收图另外叠。
- 格子内位置有偏差是正常的：`compose.py` 会按形象边界框重新落位，所以格内偏移不影响最终热点。

```bash
# 单个状态：主体任意尺寸/位置 → 固定 256 画布与热点
python scripts/compose.py raw/Wait.png theme/Wait.png --anchor 18,22 --fill 0.8
# 热点在主体中心（如 SizeAll）：--subject-anchor 0.5,0.5
# 主体压到热点附近时降低不透明度：--opacity 0.9
```

`--anchor` 与 `--sizes` 的坐标是同一套画布像素；`compose.py` 在主体放不下时会直接报错并给出溢出像素，而不是偷偷裁掉或挪动热点。

## 热点与遮挡

| 角色 | 热点落点 | 主体怎么摆 |
| --- | --- | --- |
| Arrow | 伸出的指尖或小箭头尖 | 身体向右下生长，热点左上留空 |
| IBeam | 竖梁中点 | 竖梁 2–3px 贯穿行高，脸放在梁的侧上方，不压字符行 |
| Crosshair | 准星中心 | 准星细且亮，脸部外扩 |
| SizeNS / SizeWE / SizeNWSE / SizeNESW | 方向脊线端点或中心 | 脊线必须一眼看出方向，表情跟着用力方向绷 |
| SizeAll | 中心 | 双臂张开抱举 |
| Hand | 指向点 | 抬手或手指明确朝向 |
| UpArrow | 箭尖或中心 | 向上仰角 |
| Help / AppStarting / Wait / No / NWPen | 默认左上尖端（与 Arrow 一致，便于互换） | 与 Arrow 同姿态，只改表情和道具 |

- 热点周围约 24px 内保持通透：镂空或 80%–92% 不透明度；满不透明的部分放到主体外缘。
- 半透明不能用在热点本身，否则用户看不清落点。
- 同一套主题所有层共用同一组热点比例，不要逐层手调。

## 状态与表情

| 角色 | 表情 | 道具 / 构图 |
| --- | --- | --- |
| Arrow | 原图，零改动 | 无。这是基准形象，不要加任何东西 |
| Help | 睁大眼、歪头 | 头顶「?」 |
| AppStarting | 半眯眼、若有所思 | 「…」气泡或小齿轮 |
| Wait | 皱眉、张嘴催促 | 汗滴、怒气线，身体前倾 |
| Crosshair | 眯眼瞄准 | 十字准星 |
| IBeam | 抿嘴、端着的平静 | 细竖梁，别搞成武器 |
| NWPen | 俏皮、嘴歪 | 握笔的手 |
| No | 摇头、抬手拒绝 | 红色斜杠或摆手 |
| SizeNS | 咬牙用力 | 身体纵向拉伸或压扁 |
| SizeWE | 咬牙用力 | 身体横向拉伸 |
| SizeNWSE | 咬牙绷紧 | 朝右下方向拉扯 |
| SizeNESW | 咬牙绷紧 | 朝左下方向拉扯 |
| SizeAll | 抱起、鼓劲 | 双臂张开 |
| UpArrow | 微笑、抬头 | 向上箭头或仰角 |
| Hand | 友好招手 | 抬手、指向明确 |

表情强度按「静止 → 轻微等待 → 急躁 → 拒绝」递进，`Arrow` 必须是零表情的那一档；`Wait` 是整套里情绪最强的一张。

## 不是人脸的参考图

图片里没有脸（物体、logo、纹理、动物侧影）时，不要硬画五官。改用符号和姿态表达状态，形象本体保持不变：

- 汗滴 + 怒气符号 = 急躁 / 忙碌
- 「?」「…」气泡 = 疑惑 / 等待
- 红色斜杠、摆手姿态 = 拒绝
- 速度线、倾斜或拉伸 = 用力 / 移动
- 放大缩小本体 = 提示 / 按压

任何情况下都不要改变核心识别特征（主色、轮廓、标志性部件），否则 15 个状态会变成 15 个不同角色。

## 可读性与验证

- 32px 是最低验收线：表情在该尺寸下认不出来就算不合格，别靠放大图掩盖。
- 验收图必须含实际尺寸，不能只给放大版；同时标出热点位置和主体遮住的区域。
- 应用后逐项试：桌面点选、拖选文本、拖窗口边缘、悬停链接、等待光标、禁用光标。
- 再拖一次「更改指针大小」，确认主题没被顶掉、并且确实跟着变大；这一步不通过就等于没做完（见「指针大小与主题丢失」）。
- 部分应用自绘指针，不跟随系统主题；这不是主题出错。

## 导出说明

- 顺序固定：生图产出（任意尺寸/位置）→ `compose.py` 归一化成 256 画布 → `png_to_cur.py` 写多层 `.cur`。跳过 `compose.py` 会让热点随模型摆位乱飘。
- 单层最大 256px，`--sizes` 按需给；层数越多文件越大，一般 32/48/96/128/256 够用。
- 每层都是 32 位 RGBA DIB，脚本不写 PNG 压缩层——Windows 对 CUR 里的 PNG 支持不稳。
- 不要用改后缀的方式把 PNG 当 CUR。

## 指针大小与主题丢失

Windows 的「更改指针大小」（设置 > 辅助功能 > 鼠标指针和触控）会**重造整套指针**：它按新尺寸把当前方案的文件缩放成 `%LOCALAPPDATA%\Microsoft\Windows\Cursors\<role>_eoa.cur`，再把所有角色值改写过去。若当前方案只是零散的自定义值、没有注册成命名方案，它就按 Windows Aero 重造——用户看到的就是「拖一下大小，我的指针全变回默认」。

所以尺寸这件事要三层一起做，不能只靠多层 `.cur`：

1. **多层导出**（`--sizes 32,48,64,96,128,256`）：Windows 按 `CursorBaseSize` 挑最接近的层再缩放，任何尺寸下形象都不糊。这是「真的变大变小」，不是重新生成一套小图。
2. **注册命名方案**：`apply` 会把主题写进 `HKCU\Control Panel\Cursors\Schemes`，并把当前方案名、`Scheme Source` 指向它。Windows 于是有一个正式的方案可以作为重造来源，而不是回落到 Aero。`--no-scheme` 可关闭。
3. **守护进程**：`watch` 每 2 秒比对角色值与基准尺寸，一旦发现被改写就重写回来并重新加载。改大小时不用管顺序——用户拖完滑块，主题会带着新尺寸自己回来。`apply` 的 `--base-size` 则让你在应用时一次定好尺寸。

排查顺序：先 `status`。角色指向 `_eoa.cur` 就说明被 Windows 重造过，直接 `apply` 或让 `watch` 修。只有 `Ours` 计数正常且方案名是自己那套时，才是真的生效。

限制说清楚：`watch` 是常驻进程，关掉就不再保护；`_eoa.cur` 是 Windows 的中间产物，随时可能被清掉；`Scheme Source` 的具体取值依赖 Windows 版本行为，脚本按「用户自定义方案」写入，若系统版本不认，退回第 3 层守护仍能生效。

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
