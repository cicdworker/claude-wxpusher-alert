import contextlib
import io
import importlib.util
import json
import os
from pathlib import Path
import ssl
import subprocess
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parent
PLUGIN = ROOT / "plugins/wxpusher-wait"
spec = importlib.util.spec_from_file_location("wx_test", PLUGIN / "notify.py")
hook = importlib.util.module_from_spec(spec)
spec.loader.exec_module(hook)
FAKE = "SPT_" + "offline" * 2
EVENT = {"hook_event_name": "Notification", "notification_type": "permission_prompt",
         "title": "private title", "message": "private command", "cwd": "private cwd",
         "transcript_path": "private path", "session_id": "private session"}
OK = {"code": 1000, "data": [{"code": 1000}]}


def load(name):
    return json.loads((PLUGIN / name).read_text())


class WaitTest(unittest.TestCase):
    def setUp(self):
        def activate(mock):
            self.addCleanup(mock.stop)
            return mock.start()
        self.https = activate(patch.object(hook.http.client, "HTTPSConnection"))
        self.conn = self.https.return_value
        self.res = self.conn.getresponse.return_value
        self.res.status = 200
        self.res.read.return_value = json.dumps(OK).encode()
        self.alarm = activate(patch.object(hook.signal, "alarm"))
        self.handler = activate(patch.object(hook.signal, "signal"))
        activate(patch.dict(os.environ, {hook.OPTION: FAKE, "SSLKEYLOGFILE": "invalid",
                                         "HTTPS_PROXY": "https://invalid.invalid"}, clear=True))

    def invoke(self, event=EVENT, args=None):
        buf = io.TextIOWrapper(io.BytesIO(), encoding="utf8")
        data = event if isinstance(event, bytes) else json.dumps(event).encode()
        with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
            rc = hook.run(["--deliver"] if args is None else args, io.BytesIO(data))
        buf.flush()
        out = buf.buffer.getvalue().decode()
        for private in [FAKE, "private", "raw body"]:
            self.assertNotIn(private, out)
        return rc, out

    def test_metadata(self):
        market = json.loads((ROOT / ".claude-plugin/marketplace.json").read_text())
        self.assertEqual(len(market["plugins"]), 1)
        item = market["plugins"][0]
        self.assertEqual(ROOT / item["source"], PLUGIN)
        meta = load(".claude-plugin/plugin.json")
        self.assertEqual(meta["name"], item["name"])
        field = meta["userConfig"]["spt"]
        self.assertTrue(field["sensitive"] and field["required"])
        self.assertNotIn("default", field)

    def test_only_passive_notification_hook(self):
        hooks = load("hooks/hooks.json")["hooks"]
        self.assertEqual(list(hooks), ["Notification"])
        rule, = hooks["Notification"]
        self.assertEqual(rule["matcher"], "^permission_prompt$")
        command, = rule["hooks"]
        self.assertEqual(command["type"], "command")
        self.assertTrue(command["async"])
        self.assertEqual(command["command"], "/usr/bin/python3")
        self.assertEqual(command["args"], ["-I", "-B", "${CLAUDE_PLUGIN_ROOT}/notify.py", "--deliver"])

    def test_preview(self):
        self.assertEqual(self.invoke(args=["--preview"]), (0, hook.TEXT + "\n"))
        self.assertEqual(self.invoke({}, ["--preview"]), (0, "skip\n"))
        self.assertEqual(os.environ[hook.OPTION], FAKE)
        self.https.assert_not_called()

    def test_only_matching_type(self):
        for kind in ["auth_success", "idle_prompt", "elicitation_dialog", "", None,
                     "permission_prompt_extra", "agent_needs_input"]:
            self.assertEqual(self.invoke(dict(EVENT, notification_type=kind)), (0, ""))
        for event in ["Stop", "PermissionRequest", "PreToolUse", "PostToolUse", "SubagentStop"]:
            self.assertEqual(self.invoke(dict(EVENT, hook_event_name=event)), (0, ""))
        self.https.assert_not_called()

    def test_malformed(self):
        for raw in ([], None, 3, b"\xff", b"{", b"[" * 2000, b" " * hook.SIZE + json.dumps(EVENT).encode()):
            self.assertEqual(self.invoke(raw), (0, ""))
        self.https.assert_not_called()

    def test_arguments(self):
        for args in [[], ["unused"], ["--deliver", "--preview"]]:
            self.assertEqual(self.invoke(args=args)[0], 1)
        self.https.assert_not_called()

    def test_absent_or_invalid(self):
        for bad in ["", " ", "SPT_", FAKE + "\n", "SPT_" + "a" * 241, "other", FAKE + "/"]:
            os.environ[hook.OPTION] = bad
            self.assertEqual(self.invoke()[0], 1)
        self.https.assert_not_called()

    def test_exact_body_tls_no_proxy(self):
        self.assertEqual(self.invoke(), (0, ""))
        self.https.assert_called_once()
        self.assertEqual(self.https.call_args.args, ("wxpusher.zjiecode.com",))
        config = self.https.call_args.kwargs
        self.assertEqual(config["timeout"], 5)
        self.assertTrue(config["context"].check_hostname)
        self.assertEqual(config["context"].verify_mode, ssl.CERT_REQUIRED)
        self.assertNotIn("SSLKEYLOGFILE", os.environ)
        self.assertNotIn(hook.OPTION, os.environ)
        self.conn.request.assert_called_once()
        call = self.conn.request.call_args
        self.assertEqual(call.args, ("POST", "/api/send/message/simple-push"))
        self.assertEqual(call.kwargs["headers"], {"Content-Type": "application/json"})
        self.assertEqual(json.loads(call.kwargs["body"]),
                         {"spt": FAKE, "content": hook.TEXT, "contentType": 1})
        self.conn.close.assert_called_once()
        self.assertEqual([c.args for c in self.alarm.call_args_list], [(9,), (0,)])

    def test_no_redirect_or_retry(self):
        for status in [204, 301, 302, 307, 308, 400, 429, 500]:
            self.conn.reset_mock()
            os.environ[hook.OPTION] = FAKE
            self.res.status = status
            self.assertEqual(self.invoke()[0], 1)
            self.conn.request.assert_called_once()
            self.res.read.assert_not_called()
            self.conn.close.assert_called_once()

    def test_two_result_codes(self):
        for obj in [None, {}, [], {"code": 1000}, dict(OK, data=[]), dict(OK, code=1000.0),
                    dict(OK, success=False), dict(OK, data=[{"code": 1000, "success": False}]),
                    dict(OK, data=[{"code": 1001}]), dict(OK, data=OK["data"] * 2)]:
            self.assertFalse(hook.accepted(obj))
        self.assertTrue(hook.accepted(OK))

    def test_oversize(self):
        self.res.read.return_value = b" " * 17000 + b"raw body"
        self.assertEqual(self.invoke()[0], 1)
        self.res.read.assert_called_once_with(16385)

    def test_exception_handling_in_script(self):
        cmd = load("hooks/hooks.json")["hooks"]["Notification"][0]["hooks"][0]
        args = [item.replace("${CLAUDE_PLUGIN_ROOT}", str(PLUGIN)) for item in cmd["args"]]
        bootstrap = """import sys,runpy,http.client
def offline(*args, **kw):
    raise TimeoutError('private fake failure')
http.client.HTTPSConnection=offline
sys.argv=sys.argv[1:]
runpy.run_path(sys.argv[0],run_name='__main__')
"""
        proc = subprocess.run([sys.executable, *args[:2], "-c", bootstrap, *args[2:]],
                              input=json.dumps(EVENT).encode(), capture_output=True,
                              env={hook.OPTION: FAKE}, timeout=5)
        self.assertEqual(proc.returncode, 1)
        self.assertEqual(proc.stdout, b"")
        self.assertEqual(proc.stderr, b"WxPusher: unable to confirm notification.\n")

    def test_alarm_cancels_cleanly(self):
        self.conn.request.side_effect = TimeoutError()
        with self.assertRaises(TimeoutError):
            self.invoke()
        self.conn.close.assert_called_once()
        self.alarm.assert_called_with(0)


if __name__ == "__main__":
    unittest.main()
