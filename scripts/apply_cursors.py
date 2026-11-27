"""Apply approved static .cur files to the current Windows user, or restore a backup."""

import argparse
import ctypes
import json
import os
import shutil
import struct
import sys
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4


ROLES = frozenset({
    "Arrow", "Help", "AppStarting", "Wait", "Crosshair", "IBeam", "NWPen",
    "No", "SizeNS", "SizeWE", "SizeNWSE", "SizeNESW", "SizeAll", "UpArrow", "Hand",
})
KEY_PATH = r"Control Panel\Cursors"


def require_windows():
    if sys.platform != "win32":
        raise RuntimeError("Applying cursor settings requires Windows")
    import winreg
    return winreg


def validate_cur(path: Path) -> None:
    data = path.read_bytes()
    if len(data) < 22:
        raise ValueError(f"Invalid or incomplete CUR file: {path}")
    reserved, kind, count = struct.unpack_from("<HHH", data)
    if (reserved, kind) != (0, 2) or count < 1:
        raise ValueError(f"Expected a static CUR file: {path}")
    header_end = 6 + 16 * count
    if len(data) < header_end:
        raise ValueError(f"Truncated CUR directory: {path}")
    for index in range(count):
        width, height, _, _, x, y, length, offset = struct.unpack_from("<BBBBHHII", data, 6 + 16 * index)
        width = width or 256
        height = height or 256
        if width != height or x >= width or y >= height:
            raise ValueError(f"Invalid dimensions or hotspot in image {index}: {path}")
        if offset < header_end or length < 40 or offset + length > len(data):
            raise ValueError(f"Invalid CUR image offset in image {index}: {path}")
        header_size, dib_width, dib_height, planes, bits = struct.unpack_from("<IiiHH", data, offset)
        if header_size != 40 or dib_width != width or dib_height != height * 2 or planes != 1 or bits != 32:
            raise ValueError(f"Expected a 32-bit static CUR bitmap in image {index}: {path}")


def load_manifest(path: Path) -> dict[str, Path]:
    manifest = json.loads(path.read_text(encoding="utf-8"))
    roles = manifest.get("roles")
    if not isinstance(roles, dict) or not roles:
        raise ValueError("Manifest needs a nonempty roles object")
    source_dir = path.parent.resolve()
    result = {}
    for role, filename in roles.items():
        if role not in ROLES or not isinstance(filename, str):
            raise ValueError(f"Unknown role or filename: {role}")
        if Path(filename).name != filename or Path(filename).suffix.lower() != ".cur":
            raise ValueError(f"Use a .cur filename in the manifest folder: {filename}")
        source = (source_dir / filename).resolve(strict=True)
        if source.parent != source_dir or not source.is_file():
            raise ValueError(f"CUR file must be in manifest folder: {filename}")
        validate_cur(source)
        result[role] = source
    return result


def reload_cursors() -> None:
    user32 = ctypes.WinDLL("user32", use_last_error=True)
    function = user32.SystemParametersInfoW
    function.argtypes = [ctypes.c_uint, ctypes.c_uint, ctypes.c_void_p, ctypes.c_uint]
    function.restype = ctypes.c_bool
    if not function(0x0057, 0, None, 0):
        raise OSError(ctypes.get_last_error(), "Windows could not reload cursors")


def read_values(winreg, names):
    values = []
    with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, KEY_PATH, 0, winreg.KEY_READ) as key:
        for name in names:
            try:
                value, kind = winreg.QueryValueEx(key, name)
                values.append({"name": name, "exists": True, "value": value, "kind": kind})
            except FileNotFoundError:
                values.append({"name": name, "exists": False})
    return values


def write_values(winreg, values) -> None:
    with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, KEY_PATH, 0, winreg.KEY_SET_VALUE) as key:
        for entry in values:
            name = entry["name"]
            if name not in ROLES:
                raise ValueError(f"Unknown backup role: {name}")
            if entry["exists"]:
                winreg.SetValueEx(key, name, 0, entry["kind"], entry["value"])
            else:
                try:
                    winreg.DeleteValue(key, name)
                except FileNotFoundError:
                    pass


def apply(manifest_path: Path) -> None:
    winreg = require_windows()
    sources = load_manifest(manifest_path.resolve(strict=True))
    local_app_data = os.environ.get("LOCALAPPDATA")
    if not local_app_data:
        raise RuntimeError("LOCALAPPDATA is unavailable")
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    pack_dir = Path(local_app_data) / "AIWindowsCursors" / "packs" / f"{stamp}-{uuid4().hex[:8]}"
    pack_dir.mkdir(parents=True)
    original = read_values(winreg, sources.keys())
    backup_path = pack_dir / "backup.json"
    backup_path.write_text(json.dumps({"version": 1, "values": original}, ensure_ascii=False, indent=2), encoding="utf-8")
    updates = []
    for role, source in sources.items():
        target = pack_dir / f"{role}.cur"
        shutil.copy2(source, target)
        validate_cur(target)
        updates.append({"name": role, "exists": True, "kind": winreg.REG_SZ, "value": str(target)})
    try:
        write_values(winreg, updates)
        reload_cursors()
    except Exception:
        write_values(winreg, original)
        reload_cursors()
        raise
    print(f"Applied {len(updates)} cursor roles to the current user")
    print(f"Backup: {backup_path}")
    print(f"Cursor files: {pack_dir}")


def restore(backup_path: Path) -> None:
    winreg = require_windows()
    backup = json.loads(backup_path.resolve(strict=True).read_text(encoding="utf-8"))
    values = backup.get("values")
    if backup.get("version") != 1 or not isinstance(values, list) or not values:
        raise ValueError("Invalid backup format")
    if any(not isinstance(item, dict) or item.get("name") not in ROLES or
           not isinstance(item.get("exists"), bool) for item in values):
        raise ValueError("Invalid backup roles")
    write_values(winreg, values)
    reload_cursors()
    print(f"Restored {len(values)} cursor roles from {backup_path}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    subcommands = parser.add_subparsers(dest="command", required=True)
    apply_parser = subcommands.add_parser("apply")
    apply_parser.add_argument("manifest", type=Path)
    apply_parser.add_argument("--confirmed", action="store_true", help="User approved applying this theme")
    subcommands.add_parser("restore").add_argument("backup", type=Path)
    args = parser.parse_args()
    if args.command == "apply":
        if not args.confirmed:
            raise ValueError("Apply requires --confirmed after the user approves the theme")
        apply(args.manifest)
    else:
        restore(args.backup)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, RuntimeError, KeyError, TypeError) as exc:
        raise SystemExit(f"Error: {exc}") from exc

