"""Make, list or revoke Robot API keys.

python keys_tool.py add keys.json "Sam Builder" --level api --robots sim --days 30
python keys_tool.py list keys.json
python keys_tool.py revoke keys.json "Sam Builder"
A new key is printed once and only its hash is stored.
"""
import argparse
import datetime as dt
import json
import os
import secrets

from robot_api.policy import LEVELS, hash_key


def load(path):
    return json.load(open(path, encoding="utf-8")) if os.path.exists(path) else {}


def save(path, table):
    fd = os.open(path + ".tmp", os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        json.dump(table, f, indent=1)
    os.replace(path + ".tmp", path)


def main():
    a = argparse.ArgumentParser()
    a.add_argument("cmd", choices=["add", "list", "revoke"])
    a.add_argument("file")
    a.add_argument("name", nargs="?")
    a.add_argument("--level", choices=list(LEVELS), default="read")
    a.add_argument("--robots", nargs="+", default=["sim"])
    a.add_argument("--days", type=int, default=30)
    o = a.parse_args()
    t = load(o.file)
    if o.cmd == "list":
        for v in t.values():
            print(f"{v['name']}: {v['level']}, {','.join(v['robots'])}, until {v['expires']}{' REVOKED' if v.get('revoked') else ''}")
        return
    if not o.name:
        a.error("a name is needed")
    if o.cmd == "revoke":
        hit = [v for v in t.values() if v["name"] == o.name]
        for v in hit:
            v["revoked"] = True
        save(o.file, t)
        print(f"revoked {len(hit)} key(s)")
        return
    if any(v["name"] == o.name and not v.get("revoked") for v in t.values()):
        a.error("that name already has an active key; revoke it first")
    key = "grb_" + secrets.token_urlsafe(24)
    t[hash_key(key)] = {"name": o.name, "level": o.level, "robots": o.robots, "revoked": False,
                        "expires": (dt.date.today() + dt.timedelta(days=o.days)).isoformat()}
    save(o.file, t)
    print(key)


if __name__ == "__main__":
    main()
