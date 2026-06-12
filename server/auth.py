# auth.py

import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from common.crypto import hash_password


def _data_dir():
    # sys.frozen - признак запуска из PyInstaller exe
    # в этом случае пишем рядом с exe, а не во временную папку
    if getattr(sys, "frozen", False):
        base = os.path.dirname(sys.executable)
    else:
        base = os.path.dirname(os.path.abspath(__file__))
    d = os.path.join(base, "pyremote_data")
    os.makedirs(d, exist_ok=True)
    return d


def _users_file():
    return os.path.join(_data_dir(), "users.json")


def _load():
    f = _users_file()
    if not os.path.exists(f):
        return {}
    with open(f, "r", encoding="utf-8") as fh:
        return json.load(fh)


def _save(users):
    with open(_users_file(), "w", encoding="utf-8") as fh:
        json.dump(users, fh, ensure_ascii=False, indent=2)


def add_user(login, password):
    users = _load()
    users[login] = hash_password(password)
    _save(users)


def verify_user(login, pwd_hash):
    users = _load()
    if login not in users:
        return False
    return users[login] == pwd_hash


def ensure_default_user():
    users = _load()
    if not users:
        add_user("admin", "admin123")
