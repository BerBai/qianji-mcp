# -*- coding: utf-8 -*-
"""
会话与设备文件存储。

位置（优先级）：
1. 环境变量 QIANJI_CONFIG_DIR 指定的目录
2. ~/.config/qianji-mcp/
3. 旧版位置 ~/qianji-mcp/（脚本版时代的 session.json / device.json，只读回退）

session.json 只存 uid / utoken / devid，device.json 只存 devid，均为 0600。
密码永不落盘。文件不存在或损坏时 load 返回 None，由调用方提示先登录。
"""
import json
import glob
import os
import stat
import tempfile
import warnings

_LEGACY_DIR = os.path.join(os.path.expanduser("~"), "qianji-mcp")


def config_dir():
    d = os.environ.get("QIANJI_CONFIG_DIR") or os.path.join(
        os.path.expanduser("~"), ".config", "qianji-mcp"
    )
    return d


def _path(name):
    return os.path.join(config_dir(), name)


def _legacy_path(name):
    return os.path.join(_LEGACY_DIR, name)


SESSION_PATH = _path("session.json")
DEVICE_PATH = _path("device.json")


def _warn(message):
    warnings.warn(message, RuntimeWarning, stacklevel=3)


def _read_json_state(path, require_private=False):
    """Return ``(exists, data)`` without conflating rejected files with missing."""
    try:
        st = os.lstat(path)
    except FileNotFoundError:
        return False, None
    except OSError:
        # A path that cannot be inspected must not trigger legacy fallback.
        return True, None
    if stat.S_ISLNK(st.st_mode):
        _warn(f"拒绝读取符号链接会话文件：{path}")
        return True, None
    if not stat.S_ISREG(st.st_mode):
        return True, None
    if require_private and stat.S_IMODE(st.st_mode) != 0o600:
        _warn(f"拒绝读取权限不是 0600 的会话文件：{path}")
        return True, None
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0)
    try:
        fd = os.open(path, flags)
    except OSError:
        return True, None
    try:
        fst = os.fstat(fd)
        if not stat.S_ISREG(fst.st_mode):
            return True, None
        if require_private and stat.S_IMODE(fst.st_mode) != 0o600:
            _warn(f"拒绝读取权限不是 0600 的会话文件：{path}")
            return True, None
        with os.fdopen(fd, "r", encoding="utf-8") as f:
            fd = None
            data = json.load(f)
        return True, data if isinstance(data, dict) else None
    except (FileNotFoundError, json.JSONDecodeError, UnicodeError, OSError):
        _warn(f"会话文件损坏或不是有效 UTF-8，已忽略：{path}")
        return True, None
    finally:
        if fd is not None:
            os.close(fd)


def _read_json(path, require_private=False):
    return _read_json_state(path, require_private=require_private)[1]


def _write_json(path, data):
    directory = os.path.dirname(path)
    os.makedirs(directory, mode=0o700, exist_ok=True)
    try:
        os.chmod(directory, 0o700)
    except OSError as exc:
        _warn(f"无法将会话目录权限设为 0700：{directory}（{exc}）")
        raise OSError(
            f"会话目录权限无法设为 0700，拒绝写入敏感会话：{directory}"
        ) from exc
    fd, tmp = tempfile.mkstemp(
        prefix=os.path.basename(path) + ".", dir=directory)
    replaced = False
    try:
        try:
            os.chmod(tmp, 0o600)
        except OSError as exc:
            _warn(f"无法将临时会话文件权限设为 0600：{tmp}（{exc}）")
            raise OSError(
                f"临时会话文件权限无法设为 0600，拒绝写入：{tmp}"
            ) from exc
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fd = None
            fh.write(json.dumps(data, ensure_ascii=False))
        os.replace(tmp, path)
        replaced = True
        try:
            os.chmod(path, 0o600)
        except OSError as exc:
            _warn(f"无法将会话文件权限设为 0600：{path}（{exc}）")
            raise OSError(
                f"会话文件权限无法设为 0600，拒绝保留：{path}"
            ) from exc
        try:
            mode = stat.S_IMODE(os.lstat(path).st_mode)
        except OSError as exc:
            raise OSError(f"无法校验会话文件权限：{path}（{exc}）") from exc
        if mode != 0o600:
            try:
                os.unlink(path)
            except OSError:
                pass
            raise OSError(f"会话文件权限不是 0600，拒绝保留：{path}")
    except Exception:
        if fd is not None:
            try:
                os.close(fd)
            except OSError:
                pass
        try:
            os.unlink(tmp)
        except OSError:
            pass
        if replaced:
            try:
                os.unlink(path)
            except OSError:
                pass
        raise


def load_session(path=None):
    current_path = path or SESSION_PATH
    current_exists, data = _read_json_state(current_path, require_private=True)
    if not current_exists:
        data = _read_json(_legacy_path("session.json"), require_private=True)
    if not data:
        return None
    uid, utoken, devid = data.get("uid"), data.get("utoken"), data.get("devid")
    if not uid or not utoken or not devid:
        return None
    return {"uid": str(uid), "utoken": str(utoken), "devid": str(devid)}


def save_session(session, path=None):
    _write_json(path or SESSION_PATH, session)


def delete_session():
    removed = False
    paths = [SESSION_PATH, _legacy_path("session.json")]
    for directory, name in (
            (os.path.dirname(SESSION_PATH), os.path.basename(SESSION_PATH)),
            (os.path.dirname(DEVICE_PATH), os.path.basename(DEVICE_PATH)),
            (_LEGACY_DIR, "session.json"),
            (_LEGACY_DIR, "device.json")):
        paths.extend(glob.glob(os.path.join(directory, name + ".*.tmp")))
        paths.append(os.path.join(directory, name + ".tmp"))
    for p in dict.fromkeys(paths):
        try:
            os.remove(p)
            removed = True
        except OSError:
            pass
    return removed


def load_or_create_devid(new_devid_fn):
    current_exists, data = _read_json_state(DEVICE_PATH, require_private=True)
    if not current_exists:
        data = _read_json(_legacy_path("device.json"), require_private=True)
    if data and data.get("devid"):
        return str(data["devid"])
    devid = new_devid_fn()
    _write_json(DEVICE_PATH, {"devid": devid})
    return devid
