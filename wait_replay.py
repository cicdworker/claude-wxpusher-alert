"""Offline comparison for the published wxpusher-wait v0.1.0 plugin. Python 3.9+."""

import argparse
from contextlib import redirect_stderr, redirect_stdout
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import re
from types import SimpleNamespace
from unittest.mock import Mock, patch


ROOT = Path(__file__).resolve().parent / "plugins" / "wxpusher-wait"
FILES = {
    "notify.py": "7a256caaadebd45d4e6da12bf570f2d391c559fbca1d922f22c3000095714240",
    "hooks/hooks.json": "f164a43561c7db0c79b31d3a016c6b676b82b6de1b1c3312a8d758df3881eb05",
}
ASK = {"hook_event_name": "Notification", "notification_type": "permission_prompt"}
IDLE = dict(ASK, notification_type="idle_prompt")
OTHER = {"hook_event_name": "PermissionRequest"}
NOTICE = "Claude Code 有权限请求待确认，请回到终端查看。"


def check(ok, message):
    if not ok:
        raise RuntimeError(message)


def load_plugin():
    for name, digest in FILES.items():
        raw = (ROOT / name).read_bytes().replace(b"\r\n", b"\n")
        check(hashlib.sha256(raw).hexdigest() == digest, "Use the original v0.1.0 " + name)
    config = json.loads((ROOT / "hooks/hooks.json").read_text(encoding="utf-8"))
    rule, = config["hooks"]["Notification"]
    spec = importlib.util.spec_from_file_location("wait_example", ROOT / "notify.py")
    plugin = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(plugin)
    return plugin, re.compile(rule["matcher"])


def invoke(plugin, event, result):
    # Replace dependencies on this module alone. Never pass it the host's options or a real socket.
    dummy = "SPT_" + "example" * 2
    env = {} if result == "unset" else {plugin.OPTION: dummy}
    connection = Mock()
    connection.getresponse.return_value.status = 200
    target = 1001 if result == "rejected" else 1000
    answer = {"code": 1000, "data": [{"code": target}]}
    connection.getresponse.return_value.read.return_value = json.dumps(answer).encode()
    if result == "timeout":
        connection.getresponse.side_effect = TimeoutError
    transport = SimpleNamespace(client=SimpleNamespace(HTTPSConnection=Mock(return_value=connection)))
    # Synthetic context must not be sent, even to the stub.
    raw = json.dumps(dict(event, message="DEMO_ONLY", session_id="SESSION_ONLY")).encode()
    log = io.StringIO()
    with patch.multiple(plugin, os=SimpleNamespace(environ=env), http=transport,
                        signal=Mock(), ssl=Mock()), redirect_stdout(log), redirect_stderr(log):
        try:
            rc = plugin.run(["--deliver"], io.BytesIO(raw))
        except TimeoutError:
            # Mirror notify.py's command-line guard, which exits 1 for exceptions.
            check(result == "timeout", "Unexpected timeout")
            rc = 1
    count = connection.request.call_count
    check(count == int(result != "unset"), "Unexpected request count")
    check(rc == int(result != "accepted"), "Unexpected exit code")
    check(not any(item in log.getvalue() for item in (dummy, "DEMO_ONLY", "SESSION_ONLY")),
          "Unexpected diagnostic content")
    if count:
        call = connection.request.call_args
        check(call.args == ("POST", plugin.PATH), "Only one simulated POST expected")
        payload = json.loads(call.kwargs["body"])
        check(payload == {"spt": dummy, "content": NOTICE, "contentType": 1},
              "Expected exactly one fixed message and the synthetic option")
        check(connection.getresponse.call_count == 1, "Expected one simulated response")
    return count, int(count == 1 and rc == 0), int(result == "timeout")


def replay(plugin, matcher, attempts):
    calls = posts = accepted = unknown = 0
    for event, reply in attempts:
        # Model just this release's Notification matcher, not the full Claude Code runtime.
        if event["hook_event_name"] != "Notification" or not matcher.fullmatch(event["notification_type"]):
            continue
        calls += 1
        sent, ok, uncertain = invoke(plugin, event, reply)
        posts += sent
        accepted += ok
        unknown += uncertain
    return calls, posts, accepted, unknown


def main():
    parser = argparse.ArgumentParser(description="Replay synthetic callbacks offline, never as a hook.")
    parser.add_argument("--first", choices=["accepted", "timeout", "rejected", "unset"], default="timeout",
                        help="Simulated outcome of the first invocation in the final pair")
    options = parser.parse_args()
    plugin, matcher = load_plugin()
    good = (ASK, "accepted")
    examples = [
        ("no-event", [], (0, 0, 0, 0)),
        ("request-only", [(OTHER, "accepted")], (0, 0, 0, 0)),
        ("idle-only", [(IDLE, "accepted")], (0, 0, 0, 0)),
        ("option-missing", [(ASK, "unset")], (1, 0, 0, 0)),
        ("one-match", [good, (IDLE, "accepted")], (1, 1, 1, 0)),
        ("same-input-twice", [good, good], (2, 2, 2, 0)),
        ("target-rejected", [(ASK, "rejected")], (1, 1, 0, 0)),
        ("reply-timeout", [(ASK, "timeout")], (1, 1, 0, 1)),
    ]
    print("Offline only. No real notifications.")
    print(f"{'Scenario':<20} Calls   POST   Accepted   Unknown")

    def show(label, attempts, expected):
        row = replay(plugin, matcher, attempts)
        check(row == expected, "Unexpected scenario result: " + label)
        print(f"{label:<20} {row[0]:5} {row[1]:6} {row[2]:10} {row[3]:9}")

    for label, attempts, expected in examples:
        show(label, attempts, expected)
    print("\nCompare the same input before and after an extra manual run. First:", options.first)
    expected = {
        "accepted": (1, 1, 1, 0),
        "timeout": (1, 1, 0, 1),
        "rejected": (1, 1, 0, 0),
        "unset": (1, 0, 0, 0),
    }[options.first]
    first = (ASK, options.first)
    show("stop-here", [first], expected)
    show("manually-run-again", [first, good], tuple(a + b for a, b in zip(expected, (1, 1, 1, 0))))
    print("Checks passed. Accepted does not measure device delivery.")


if __name__ == "__main__":
    main()
