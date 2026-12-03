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
import os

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


def _read_json(path):
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, dict) else None
    except (FileNotFoundError, json.JSONDecodeError, OSError):
        return None


def _write_json(path, data):
    os.makedirs(os.path.dirname(path), mode=0o700, exist_ok=True)
    tmp = path + ".tmp"
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    try:
        os.write(fd, json.dumps(data, ensure_ascii=False).encode("utf-8"))
    finally:
        os.close(fd)
    os.replace(tmp, path)
    os.chmod(path, 0o600)


def load_session(path=None):
    data = _read_json(path or SESSION_PATH) or _read_json(_legacy_path("session.json"))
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
    for p in (SESSION_PATH, _legacy_path("session.json")):
        try:
            os.remove(p)
            removed = True
        except OSError:
            pass
    return removed


def load_or_create_devid(new_devid_fn):
    data = _read_json(DEVICE_PATH) or _read_json(_legacy_path("device.json"))
    if data and data.get("devid"):
        return str(data["devid"])
    devid = new_devid_fn()
    _write_json(DEVICE_PATH, {"devid": devid})
    return devid
