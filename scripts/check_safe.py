"""Stops building details from being shared by accident: python scripts/check_safe.py

Looks in every file you could commit, and with --history at every line ever committed.
gitleaks looks for passwords and keys; this looks for addresses, IDs and private files.
It catches slips, not everything. Read your own change before you share it.
"""
import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
RULES = {
    "private network address": r"(?<![\d.])(?:10\.\d{1,3}|192\.168|172\.(?:1[6-9]|2\d|3[01])|100\.(?:6[4-9]|[7-9]\d|1[01]\d|12[0-7]))\.\d{1,3}\.\d{1,3}(?!\d|\.\d)",
    "hardware address": r"\b(?:[0-9A-Fa-f]{2}[:-]){5}[0-9A-Fa-f]{2}\b|\b(?:[0-9A-Fa-f]{4}\.){2}[0-9A-Fa-f]{4}\b",
    "Slack ID or webhook": r"\b[CUWTGDB]0(?=[A-Z0-9]*\d)[A-Z0-9]{8,10}\b|hooks\.slack\.com/services/\w",
    "network or vault reference": r"(?i)\bvlan\s*\d+|\bhu" + r"du\b",
    "internal web address": r"(?i)\b[a-z0-9-]+\.(?:ui\.direct|ts\.net|huducloud\.com)\b",
    "Home Assistant token": r"\beyJ[A-Za-z0-9_-]{20,}\.[A-Za-z0-9_-]{20,}\.",
}
ALLOWED = {  # whole ranges and textbook examples, used by docker/net.sh, ha/start.py and the tests
    "10.0.0.0", "172.16.0.0", "192.168.0.0", "100.64.0.0", "10.0.0.1", "172.31.255.254", "192.168.1.1", "100.64.0.1"}
PRIVATE_FILE = re.compile(r"(^|/)(\.env[^/]*|keys\.json|secrets\.yaml|[^/]+\.(pem|key))$|(^|/)\.storage/")
BINARY = {".png", ".jpg", ".jpeg", ".gif", ".ico", ".wav", ".mp3", ".pdf"}


def git(*args):
    r = subprocess.run(["git", "-c", "safe.directory=*", *args], cwd=ROOT, capture_output=True)
    if r.returncode:
        sys.exit("git could not read this folder: " + r.stderr.decode(errors="replace").strip())
    return r.stdout.decode("utf-8", errors="replace")


def look(where, text):
    return [f"{where}: {what}" for what, rule in RULES.items()
            if any(m.group(0) not in ALLOWED for m in re.finditer(rule, text))]


found = []
for name in filter(None, git("ls-files", "-z", "--cached", "--others", "--exclude-standard").split("\0")):
    path = ROOT / name
    if PRIVATE_FILE.search(name):
        found.append(f"{name}: this file must never be committed")
    found += look(f"file name {name}", name)
    if not path.is_file() or path.suffix.lower() in BINARY:
        continue
    try:
        text = path.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        found.append(f"{name}: not plain text, so it can't be checked")
        continue
    for n, line in enumerate(text.splitlines(), 1):
        found += look(f"{name}:{n}", line)

if "--history" in sys.argv:
    where = "history"
    for line in git("log", "--all", "-p", "--no-color", "--format=commit %h").splitlines():
        if line.startswith("commit "):
            where = line
        elif line.startswith("+"):
            found += look(f"{where} (removed later, but still in history)", line)

print("\n".join(dict.fromkeys(found)) or "Nothing private found.")
sys.exit(bool(found))
