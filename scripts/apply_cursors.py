"""Apply approved static .cur files to the current Windows user, keep them across pointer-size changes, restore a backup, or reset to a built-in scheme."""

import argparse
import ctypes
import json
import os
import shutil
import struct
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4


ROLES = (
    "Arrow", "Help", "AppStarting", "Wait", "Crosshair", "IBeam", "NWPen",
    "No", "SizeNS", "SizeWE", "SizeNWSE", "SizeNESW", "SizeAll", "UpArrow", "Hand",
)
ROLE_SET = frozenset(ROLES)
KEY_PATH = r"Control Panel\Cursors"
SCHEMES_KEY = r"Control Panel\Cursors\Schemes"
HKLM_SCHEMES_KEY = r"SOFTWARE\Microsoft\Windows\CurrentVersion\Control Panel\Cursors\Schemes"
BASE_SIZE_VALUE = "CursorBaseSize"
SCHEME_SOURCE_VALUE = "Scheme Source"
DEFAULT_VALUE = ""
MIN_BASE_SIZE = 16
MAX_BASE_SIZE = 256
DEFAULT_SCHEME = "Windows Aero"
DEFAULT_BASE_SIZE = 32
# The Windows pointer-size slider has 15 steps; step 1 is 32px and each step adds 16px.
SIZE_STEP_MIN = 1
SIZE_STEP_MAX = 15
SIZE_STEP_PX = 16
SIZE_STEP_BASE = 32
DEFAULT_SIZE_STEP = 3
# The built-in Aero scheme leaves these two empty; fall back to the classic files.
CLASSIC_FALLBACKS = {"Crosshair": "cross_r.cur", "IBeam": "beam_r.cur"}
# Where Windows writes .cur files it regenerates when the pointer size changes.
GENERATED_DIR = Path(os.environ.get("LOCALAPPDATA", "")) / "Microsoft" / "Windows" / "Cursors"
OURS_DIR_NAME = "AIWindowsCursors"


def require_windows():
    if sys.platform != "win32":
        raise RuntimeError("Applying cursor settings requires Windows")
    import winreg
    return winreg


def layer_sizes(path: Path) -> list[int]:
    data = path.read_bytes()
    if len(data) < 6:
        raise ValueError(f"Invalid or incomplete CUR file: {path}")
    _, kind, count = struct.unpack_from("<HHH", data)
    if kind != 2 or count < 1:
        raise ValueError(f"Expected a static CUR file: {path}")
    sizes = []
    for index in range(count):
        if len(data) < 6 + 16 * (index + 1):
            raise ValueError(f"Truncated CUR directory: {path}")
        width = struct.unpack_from("<BBBBHHII", data, 6 + 16 * index)[0]
        sizes.append(width or 256)
    return sizes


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
        if role not in ROLE_SET or not isinstance(filename, str):
            raise ValueError(f"Unknown role or filename: {role}")
        if Path(filename).name != filename or Path(filename).suffix.lower() != ".cur":
            raise ValueError(f"Use a .cur filename in the manifest folder: {filename}")
        source = (source_dir / filename).resolve(strict=True)
        if source.parent != source_dir or not source.is_file():
            raise ValueError(f"CUR file must be in manifest folder: {filename}")
        validate_cur(source)
        result[role] = source
    return result


def scheme_string(paths: dict[str, str]) -> str:
    """Windows stores a scheme as comma-separated paths in this fixed order."""
    return ",".join(paths.get(role, "") for role in ROLES)


def detect_drift(current: dict[str, str], expected: dict[str, str], current_base, applied_base,
                 current_name: str, scheme_name: str) -> list[str]:
    """Return human-readable reasons the applied theme is no longer in effect."""
    reasons = []
    lost = sorted(role for role, path in expected.items() if current.get(role, "") != path)
    if lost:
        reasons.append("roles overwritten: " + ", ".join(lost))
    if applied_base is not None and current_base != applied_base:
        reasons.append(f"pointer base size now {current_base} (applied at {applied_base})")
    if scheme_name and current_name != scheme_name:
        reasons.append(f"active scheme now '{current_name or '(none)'}'")
    return reasons


def reload_cursors() -> None:
    user32 = ctypes.WinDLL("user32", use_last_error=True)
    function = user32.SystemParametersInfoW
    function.argtypes = [ctypes.c_uint, ctypes.c_uint, ctypes.c_void_p, ctypes.c_uint]
    function.restype = ctypes.c_bool
    if not function(0x0057, 0, None, 0):
        raise OSError(ctypes.get_last_error(), "Windows could not reload cursors")


def read_key_values(winreg, key_path: str, names) -> list[dict]:
    values = []
    with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, key_path, 0, winreg.KEY_READ) as key:
        for name in names:
            try:
                value, kind = winreg.QueryValueEx(key, name)
                values.append({"name": name, "exists": True, "value": value, "kind": kind})
            except FileNotFoundError:
                values.append({"name": name, "exists": False})
    return values


def write_key_values(winreg, key_path: str, values, allowed) -> None:
    with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, key_path, 0, winreg.KEY_SET_VALUE) as key:
        for entry in values:
            name = entry["name"]
            if name not in allowed:
                raise ValueError(f"Unknown value name: {name!r}")
            if entry["exists"]:
                winreg.SetValueEx(key, name, 0, entry["kind"], entry["value"])
            else:
                try:
                    winreg.DeleteValue(key, name)
                except FileNotFoundError:
                    pass


def read_current(winreg) -> tuple[dict[str, str], int | None, str]:
    roles = {}
    base = None
    name = ""
    with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, KEY_PATH, 0, winreg.KEY_READ) as key:
        for role in ROLES:
            try:
                roles[role], _ = winreg.QueryValueEx(key, role)
            except FileNotFoundError:
                roles[role] = ""
        for value_name, target in ((BASE_SIZE_VALUE, "base"), (DEFAULT_VALUE, "name")):
            try:
                value, _ = winreg.QueryValueEx(key, value_name)
            except FileNotFoundError:
                value = None
            if target == "base":
                base = value
            else:
                name = value or ""
    return roles, base, name


def size_for_step(step: int) -> int:
    """Convert the Windows 1-15 pointer-size slider position to CursorBaseSize pixels."""
    if not SIZE_STEP_MIN <= step <= SIZE_STEP_MAX:
        raise ValueError(f"Pointer size step must be between {SIZE_STEP_MIN} and {SIZE_STEP_MAX}")
    return SIZE_STEP_BASE + SIZE_STEP_PX * (step - SIZE_STEP_MIN)


def step_for_size(size: int | None) -> int | None:
    if size is None:
        return None
    step = round((size - SIZE_STEP_BASE) / SIZE_STEP_PX) + SIZE_STEP_MIN
    return step if SIZE_STEP_MIN <= step <= SIZE_STEP_MAX else None


def describe_size(size: int | None) -> str:
    if size is None:
        return "unset (Windows default)"
    step = step_for_size(size)
    return f"{size}px (slider step {step} of {SIZE_STEP_MAX})" if step else f"{size}px"


def write_base_size(winreg, size: int) -> None:
    if not MIN_BASE_SIZE <= size <= MAX_BASE_SIZE:
        raise ValueError(f"Base size must be between {MIN_BASE_SIZE} and {MAX_BASE_SIZE}")
    with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, KEY_PATH, 0, winreg.KEY_SET_VALUE) as key:
        winreg.SetValueEx(key, BASE_SIZE_VALUE, 0, winreg.REG_DWORD, size)


def register_scheme(winreg, name: str, paths: dict[str, str]) -> None:
    with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, SCHEMES_KEY, 0, winreg.KEY_SET_VALUE) as key:
        winreg.SetValueEx(key, name, 0, winreg.REG_SZ, scheme_string(paths))
    with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, KEY_PATH, 0, winreg.KEY_SET_VALUE) as key:
        winreg.SetValueEx(key, DEFAULT_VALUE, 0, winreg.REG_SZ, name)
        # 2 is what both the built-in Aero scheme and installed third-party schemes carry on Windows 10/11.
        winreg.SetValueEx(key, SCHEME_SOURCE_VALUE, 0, winreg.REG_DWORD, 2)


def builtin_scheme_paths(winreg, name: str) -> list[str]:
    """Read a built-in scheme from HKLM, keeping empty slots so positions stay aligned with ROLES."""
    with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, HKLM_SCHEMES_KEY, 0, winreg.KEY_READ) as key:
        value, _ = winreg.QueryValueEx(key, name)
    entries = [os.path.expandvars(item.strip()) for item in str(value).split(",")]
    # The tail is a localized-name reference such as @C:\WINDOWS\system32\main.cpl,-1020
    return [item for item in entries if not item.startswith("@")]


def reset(scheme: str = DEFAULT_SCHEME, reset_size: bool = False, dry_run: bool = False) -> None:
    """Restore a built-in Windows scheme, e.g. 'Windows Aero'."""
    winreg = require_windows()
    entries = builtin_scheme_paths(winreg, scheme)
    if not any(entries):
        raise ValueError(f"Built-in scheme is empty or unknown: {scheme}")
    cursors_root = Path(os.environ.get("SystemRoot", r"C:\Windows")) / "Cursors"
    updates = []
    skipped = []
    for index, role in enumerate(ROLES):
        entry = entries[index] if index < len(entries) else ""
        if not entry:
            fallback = CLASSIC_FALLBACKS.get(role)
            candidate = cursors_root / fallback if fallback else None
            if candidate is None or not candidate.is_file():
                skipped.append(role)
                continue
            entry = str(candidate)
        if not Path(entry).is_file():
            raise ValueError(f"Built-in scheme file is missing: {entry}")
        updates.append({"name": role, "exists": True, "kind": winreg.REG_SZ, "value": entry})
    size = DEFAULT_BASE_SIZE if reset_size else None
    if dry_run:
        print(f"Would reset {len(updates)} roles to '{scheme}':")
        for item in updates:
            print(f"  {item['name']:<12} {item['value']}")
        if skipped:
            print("Left untouched (no built-in file): " + ", ".join(skipped))
        print(f"Would set scheme name '{scheme}' and pointer size "
              f"{size if size is not None else '(unchanged)'}")
        return
    write_key_values(winreg, KEY_PATH, updates, ROLE_SET)
    with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, KEY_PATH, 0, winreg.KEY_SET_VALUE) as key:
        winreg.SetValueEx(key, DEFAULT_VALUE, 0, winreg.REG_SZ, scheme)
        winreg.SetValueEx(key, SCHEME_SOURCE_VALUE, 0, winreg.REG_DWORD, 2)
        if size is not None:
            winreg.SetValueEx(key, BASE_SIZE_VALUE, 0, winreg.REG_DWORD, size)
    reload_cursors()
    print(f"Reset {len(updates)} roles to '{scheme}'")
    if skipped:
        print("Left untouched (no built-in file): " + ", ".join(skipped))
    print("Pointer size: " + (describe_size(size) if size is not None else "unchanged"))
    print("Other saved schemes are kept; pick them again in Mouse Properties if needed.")


def apply(manifest_path: Path, base_size: int | None = None, scheme_name: str = "MyCursor-skill",
          register: bool = True, keep_size: bool = False) -> dict:
    winreg = require_windows()
    if base_size is None and not keep_size:
        base_size = size_for_step(DEFAULT_SIZE_STEP)
    sources = load_manifest(manifest_path.resolve(strict=True))
    local_app_data = os.environ.get("LOCALAPPDATA")
    if not local_app_data:
        raise RuntimeError("LOCALAPPDATA is unavailable")
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    pack_dir = Path(local_app_data) / OURS_DIR_NAME / "packs" / f"{stamp}-{uuid4().hex[:8]}"
    pack_dir.mkdir(parents=True)

    role_backup = read_key_values(winreg, KEY_PATH, sources.keys())
    extra_backup = read_key_values(winreg, KEY_PATH, (BASE_SIZE_VALUE, SCHEME_SOURCE_VALUE, DEFAULT_VALUE))
    scheme_existed = False
    scheme_old = None
    if register:
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, SCHEMES_KEY, 0, winreg.KEY_READ) as key:
                scheme_old, _ = winreg.QueryValueEx(key, scheme_name)
                scheme_existed = True
        except FileNotFoundError:
            scheme_existed = False

    applied: dict[str, str] = {}
    for role, source in sources.items():
        target = pack_dir / f"{role}.cur"
        shutil.copy2(source, target)
        validate_cur(target)
        applied[role] = str(target)

    backup_path = pack_dir / "backup.json"
    backup_path.write_text(json.dumps({
        "version": 2,
        "values": role_backup,
        "extra": extra_backup,
        "scheme": {"name": scheme_name, "existed": scheme_existed, "value": scheme_old},
    }, ensure_ascii=False, indent=2), encoding="utf-8")

    previous_base = next((item.get("value") for item in extra_backup if item["name"] == BASE_SIZE_VALUE), None)
    try:
        if base_size is not None:
            write_base_size(winreg, base_size)
        write_key_values(winreg, KEY_PATH, [
            {"name": role, "exists": True, "kind": winreg.REG_SZ, "value": path}
            for role, path in applied.items()
        ], ROLE_SET)
        if register:
            register_scheme(winreg, scheme_name, applied)
        reload_cursors()
    except Exception:
        write_key_values(winreg, KEY_PATH, role_backup, ROLE_SET)
        write_key_values(winreg, KEY_PATH, extra_backup, {BASE_SIZE_VALUE, SCHEME_SOURCE_VALUE, DEFAULT_VALUE})
        reload_cursors()
        raise

    active_base = base_size if base_size is not None else previous_base
    thin = [role for role, path in applied.items()
            if active_base and max(layer_sizes(Path(path))) < active_base]
    print(f"Applied {len(applied)} cursor roles to the current user")
    print(f"Pointer base size: {describe_size(active_base)}")
    if active_base is not None and active_base < 64:
        print("Note: below 64px the character badge is hard to read; raise it with --size-step or --base-size.")
    if register:
        print(f"Registered scheme: {scheme_name}")
    if thin:
        print("Warning: layers smaller than the base size, Windows will upscale these: " + ", ".join(sorted(thin)))
    print(f"Backup: {backup_path}")
    print(f"Cursor files: {pack_dir}")
    print("If the pointer size slider replaces these later, run 'watch' or apply again.")
    return {"pack_dir": pack_dir, "roles": applied, "base_size": active_base, "scheme_name": scheme_name}


def repair(data: dict) -> None:
    """Re-assert an already applied theme without touching the pointer base size."""
    winreg = require_windows()
    applied = {role: path for role, path in data["roles"].items() if Path(path).is_file()}
    if not applied:
        raise RuntimeError("Cursor files are gone; apply the theme again")
    write_key_values(winreg, KEY_PATH, [
        {"name": role, "exists": True, "kind": winreg.REG_SZ, "value": path}
        for role, path in applied.items()
    ], ROLE_SET)
    if data["scheme_name"]:
        register_scheme(winreg, data["scheme_name"], applied)
    reload_cursors()


def restore(backup_path: Path) -> None:
    winreg = require_windows()
    backup = json.loads(backup_path.resolve(strict=True).read_text(encoding="utf-8"))
    values = backup.get("values")
    version = backup.get("version")
    if version not in (1, 2) or not isinstance(values, list) or not values:
        raise ValueError("Invalid backup format")
    if any(not isinstance(item, dict) or item.get("name") not in ROLE_SET or
           not isinstance(item.get("exists"), bool) for item in values):
        raise ValueError("Invalid backup roles")
    write_key_values(winreg, KEY_PATH, values, ROLE_SET)
    extra = backup.get("extra")
    if version == 2 and isinstance(extra, list):
        write_key_values(winreg, KEY_PATH, extra, {BASE_SIZE_VALUE, SCHEME_SOURCE_VALUE, DEFAULT_VALUE})
    scheme = backup.get("scheme")
    if version == 2 and isinstance(scheme, dict) and scheme.get("name"):
        with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, SCHEMES_KEY, 0, winreg.KEY_SET_VALUE) as key:
            if scheme.get("existed") and isinstance(scheme.get("value"), str):
                winreg.SetValueEx(key, scheme["name"], 0, winreg.REG_SZ, scheme["value"])
            else:
                try:
                    winreg.DeleteValue(key, scheme["name"])
                except FileNotFoundError:
                    pass
    reload_cursors()
    print(f"Restored {len(values)} cursor roles from {backup_path}")


def status(manifest_path: Path | None) -> None:
    winreg = require_windows()
    roles, base, name = read_current(winreg)
    print(f"Active scheme: {name or '(none)'}")
    print(f"Pointer base size: {describe_size(base)}")
    if manifest_path is not None:
        wanted = set(load_manifest(manifest_path.resolve(strict=True)))
        print(f"Manifest covers: {', '.join(sorted(wanted))}")
    else:
        wanted = set()
    generated = []
    ours = []
    for role in ROLES:
        path = roles[role]
        marker = ""
        if path and Path(path).name.endswith("_eoa.cur") and "Microsoft\\Windows\\Cursors" in path:
            marker = "  <- regenerated by Windows (size slider)"
            generated.append(role)
        elif path and OURS_DIR_NAME in path:
            marker = "  <- ours"
            ours.append(role)
        elif wanted and role in wanted:
            marker = "  <- expected ours, currently replaced"
        print(f"  {role:<12} {path or '(unset)'}{marker}")
    print(f"Ours: {len(ours)}   Windows-regenerated: {len(generated)}")
    if generated:
        print("Verdict: the size slider replaced the theme. Re-apply, then keep 'watch' running.")


def watch(manifest_path: Path, interval: float, once: bool, base_size: int | None = None,
          keep_size: bool = False) -> None:
    data = apply(manifest_path, base_size, keep_size=keep_size)
    print(f"Watching every {interval:g}s for pointer-size resets; Ctrl+C to stop.")
    checks = 0
    while True:
        winreg = require_windows()
        roles, base, name = read_current(winreg)
        reasons = detect_drift(roles, data["roles"], base, data["base_size"], name, data["scheme_name"])
        if reasons:
            print(f"[{datetime.now().strftime('%H:%M:%S')}] drift detected: " + "; ".join(reasons))
            repair(data)
            data["base_size"] = base
            print(f"[{datetime.now().strftime('%H:%M:%S')}] theme re-applied at base size {base}")
        checks += 1
        if once:
            print(f"Single check done ({checks}); no repair needed." if not reasons else "Single check done.")
            return
        time.sleep(interval)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    subcommands = parser.add_subparsers(dest="command", required=True)

    apply_parser = subcommands.add_parser("apply")
    apply_parser.add_argument("manifest", type=Path)
    apply_parser.add_argument("--confirmed", action="store_true", help="User approved applying this theme")
    apply_parser.add_argument("--size-step", type=int, default=DEFAULT_SIZE_STEP,
                              help=f"Windows pointer-size slider step {SIZE_STEP_MIN}-{SIZE_STEP_MAX} "
                                   f"(default {DEFAULT_SIZE_STEP} = {size_for_step(DEFAULT_SIZE_STEP)}px)")
    apply_parser.add_argument("--base-size", type=int, default=None,
                              help=f"write CursorBaseSize directly ({MIN_BASE_SIZE}-{MAX_BASE_SIZE}px), overrides --size-step")
    apply_parser.add_argument("--keep-size", action="store_true",
                              help="keep the current pointer size instead of setting --size-step")
    apply_parser.add_argument("--scheme-name", default="MyCursor-skill", help="named scheme shown in Mouse Properties")
    apply_parser.add_argument("--no-scheme", action="store_true", help="skip registering a named scheme")

    restore_parser = subcommands.add_parser("restore")
    restore_parser.add_argument("backup", type=Path)

    status_parser = subcommands.add_parser("status")
    status_parser.add_argument("manifest", type=Path, nargs="?")

    reset_parser = subcommands.add_parser("reset", help="restore a built-in Windows scheme in one command")
    reset_parser.add_argument("--scheme", default=DEFAULT_SCHEME, help=f"built-in scheme name, default '{DEFAULT_SCHEME}'")
    reset_parser.add_argument("--reset-size", action="store_true",
                              help=f"also set the pointer base size back to {DEFAULT_BASE_SIZE}")
    reset_parser.add_argument("--dry-run", action="store_true", help="print what would change, write nothing")

    watch_parser = subcommands.add_parser("watch")
    watch_parser.add_argument("manifest", type=Path)
    watch_parser.add_argument("--confirmed", action="store_true", help="User approved applying and keeping this theme")
    watch_parser.add_argument("--size-step", type=int, default=DEFAULT_SIZE_STEP,
                              help=f"pointer-size slider step to apply first (default {DEFAULT_SIZE_STEP})")
    watch_parser.add_argument("--keep-size", action="store_true", help="keep the current pointer size")
    watch_parser.add_argument("--interval", type=float, default=2.0, help="seconds between checks")
    watch_parser.add_argument("--once", action="store_true", help="check a single time and exit")

    args = parser.parse_args()
    if args.command == "apply":
        if not args.confirmed:
            raise ValueError("Apply requires --confirmed after the user approves the theme")
        if args.keep_size and args.base_size is not None:
            raise ValueError("--keep-size and --base-size cannot be combined")
        base_size = None if args.keep_size else (
            args.base_size if args.base_size is not None else size_for_step(args.size_step))
        apply(args.manifest, base_size, args.scheme_name, not args.no_scheme, keep_size=args.keep_size)
    elif args.command == "restore":
        restore(args.backup)
    elif args.command == "status":
        status(args.manifest)
    elif args.command == "reset":
        reset(args.scheme, args.reset_size, args.dry_run)
    else:
        if not args.confirmed:
            raise ValueError("Watch requires --confirmed after the user approves the theme")
        base_size = None if args.keep_size else size_for_step(args.size_step)
        watch(args.manifest, args.interval, args.once, base_size, args.keep_size)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("Stopped watching")
    except (OSError, ValueError, RuntimeError, KeyError, TypeError) as exc:
        raise SystemExit(f"Error: {exc}") from exc
