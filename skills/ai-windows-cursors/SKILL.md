---
name: ai-windows-cursors
description: Turn a user's reference image into a coordinated set of static Windows mouse cursors, preview them for approval, then apply or restore the current user's pointer settings. Use for requests to design or install a custom Windows cursor theme from an image.
---

# AI Windows cursors

Create a usable static pointer set from a reference image. Keep visual approval separate from changing Windows settings.

## Workflow

1. If the user has not supplied a reference image, ask them to send one. Ask only for design choices that materially affect the result. Explain that Windows pointer roles are states such as text, link, move, and resize. A distinct single-click or double-click visual effect requires a separate running program and is outside this static skill.
2. Derive a consistent visual language from the image. Generate transparent PNGs for the roles below. Keep silhouettes recognizable at 32–64 px, with enough contrast on both light and dark backgrounds. Do not shrink the whole reference image into each pointer. For text selection, keep a clear I-beam; for resizing, preserve direction; for unavailable, make the prohibition clear.
3. Provide a contact sheet showing every role at actual size on light and dark backgrounds, plus enlarged detail. Label each role and mark its hotspot. Ask for approval or requested revisions. Do not convert and apply until the user approves the final images. Image approval authorizes the agreed current-user pointer change; if the user only approves the art, ask before application.
4. Put approved, square transparent PNGs in a durable theme folder and create `manifest.json` from the example below. Choose one hotspot per role; an arrow's hotspot is its tip, an I-beam's is its central text insertion point, symmetric resize/move cursors use their center. Keep each hotspot inside the bitmap. Run `scripts/png_to_cur.py` for each role. It requires Pillow (`python -m pip install Pillow` if absent). Find an available Python executable first; `python` might not be on PATH. Check the generated `.cur` files and manifest against the approved preview.
5. On Windows, run `python scripts/apply_cursors.py apply <absolute manifest.json path> --confirmed` after the user's application approval. The script validates files, saves the current user's affected registry values under LocalAppData, copies the approved cursors to a durable location, applies only the listed roles, and reloads system cursors. Report the backup path. Confirm in Mouse Properties > Pointers and by observing representative roles in use. Some applications draw their own pointers and may not follow the system theme.
6. If requested, restore with `python scripts/apply_cursors.py restore <absolute backup.json path>`. Verify representative roles again. Never delete the durable cursor files while the theme is active.

## Standard roles

Use the exact manifest keys shown here. It is fine to leave a role untouched when no approved design exists for it; never silently assign the ordinary arrow to every role. `SizeAll` covers the Windows move role, which some drag interactions use; apps can supply their own drag pointer.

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

Example `manifest.json` (use only approved roles and actual generated file names):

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

Convert a PNG with `python scripts/png_to_cur.py <input.png> <output.cur> --size 48 --hotspot 0,0`. Set the hotspot deliberately for each role; `0,0` is only an example for a top-left arrow tip. The converter outputs one 32-bit static image per `.cur` file. Do not rename a PNG to `.cur`.

## Application boundary

Never apply a preview, an unapproved revision, or an incomplete theme by assumption. Before application, inspect the actual manifest and cursor files and identify the current Windows user. Apply only to HKCU. Do not request administrator rights or write to `C:\Windows\Cursors`. If policy blocks registry changes, explain the block and offer the approved `.cur` files for manual selection through Mouse Properties > Pointers.

