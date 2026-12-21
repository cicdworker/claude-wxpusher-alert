"""Send one fixed reminder on a Claude Code permission-prompt notification."""
import http.client
import json
import os
import re
import signal
import ssl
import sys

HOST = "wxpusher.zjiecode.com"
PATH = "/api/send/message/simple-push"
TEXT = "Claude Code 有权限请求待确认，请回到终端查看。"
OPTION = "CLAUDE_PLUGIN_OPTION_SPT"
SIZE = 1024 * 1024


def matches(stream):
    # Do not open transcript_path or use message, title, cwd or command.
    data = stream.read(SIZE + 1)
    if len(data) > SIZE:
        return False
    try:
        event = json.loads(data.decode("utf-8"))
    except (ValueError, RecursionError):
        return False
    return (isinstance(event, dict) and event.get("hook_event_name") == "Notification"
            and event.get("notification_type") == "permission_prompt")


def accepted(result):
    def ok(item):
        return (isinstance(item, dict) and type(item.get("code")) is int
                and item["code"] == 1000 and item.get("success", True) is True)
    if not ok(result):
        return False
    items = result.get("data")
    return isinstance(items, list) and len(items) == 1 and ok(items[0])


def deliver(spt):
    # Direct TLS only. No ambient proxy, redirects, automatic retry or response logs.
    for key in ("SSLKEYLOGFILE", "SSL_CERT_FILE", "SSL_CERT_DIR"):
        os.environ.pop(key, None)
    conn = http.client.HTTPSConnection(HOST, context=ssl.create_default_context(), timeout=5)
    try:
        payload = json.dumps({"spt": spt, "content": TEXT, "contentType": 1},
                             ensure_ascii=False).encode("utf-8")
        conn.request("POST", PATH, body=payload, headers={"Content-Type": "application/json"})
        response = conn.getresponse()
        if response.status != 200:
            return False
        raw = response.read(16385)
        return len(raw) <= 16384 and accepted(json.loads(raw.decode("utf-8")))
    finally:
        conn.close()


def run(argv, stream):
    if argv not in (["--preview"], ["--deliver"]):
        print("Use --preview with a synthetic event on stdin.", file=sys.stderr)
        return 1
    match = matches(stream)
    if argv == ["--preview"]:
        sys.stdout.buffer.write(((TEXT if match else "skip") + "\n").encode())
        return 0
    if not match:
        return 0
    value = os.environ.pop(OPTION, "")
    if not re.fullmatch(r"SPT_[A-Za-z0-9_-]{8,240}", value):
        print("WxPusher: check plugin configuration.", file=sys.stderr)
        return 1

    def expired(_sig, _frame):
        raise TimeoutError

    signal.signal(signal.SIGALRM, expired)
    signal.alarm(9)
    try:
        confirmed = deliver(value)
    finally:
        signal.alarm(0)
    if not confirmed:
        print("WxPusher: acceptance unconfirmed.", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    try:
        sys.exit(run(sys.argv[1:], sys.stdin.buffer))
    except Exception:
        print("WxPusher: unable to confirm notification.", file=sys.stderr)
        sys.exit(1)
