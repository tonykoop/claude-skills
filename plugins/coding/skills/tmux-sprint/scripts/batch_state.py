"""Shared batch state primitives."""

import os
import json
import secrets
import re

ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,62}")
GOOD = {"delivered", "approved"}
LIVE = {"queued", "running"}
VERDICTS = {"APPROVE": "approved", "CHANGES": "changes", "BLOCKED": "blocked"}


def require(value, why):
    if not value:
        raise ValueError(why)


def atomic(path, data):
    tmp = path.with_name("." + secrets.token_hex(12))
    with tmp.open("x") as out:
        json.dump(data, out, indent=2)
        out.flush()
        os.fsync(out.fileno())
    os.replace(tmp, path)


def read(path):
    return json.loads(path.read_text())


def name(x):
    return isinstance(x, str) and ID.fullmatch(x)
