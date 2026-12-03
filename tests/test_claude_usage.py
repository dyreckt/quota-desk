import importlib.util
import json
import tempfile
import unittest
from contextlib import ExitStack
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch

from agent.account_usage import AccountUsageSnapshot, AccountUsageWindow
from fastapi import FastAPI
from fastapi.testclient import TestClient


spec = importlib.util.spec_from_file_location(
    "quota_desk_backend", Path(__file__).resolve().parents[1] / "dashboard" / "plugin_api.py"
)
assert spec is not None and spec.loader is not None
desk = importlib.util.module_from_spec(spec)
spec.loader.exec_module(desk)


class ClaudeUsageTests(unittest.TestCase):
    def setUp(self):
        stack = self.enterContext(ExitStack())
        self.cache = Path(stack.enter_context(tempfile.TemporaryDirectory()))
        stack.enter_context(patch.object(desk, "_cache_dir", return_value=self.cache))
        stack.enter_context(patch.object(desk, "_HISTORY_LAST_WRITE", 0.0))
        self.fetch = stack.enter_context(patch("agent.account_usage.fetch_account_usage"))
        self.observed = datetime(2030, 2, 1, tzinfo=timezone.utc)
        self.reset = datetime(2030, 2, 6, tzinfo=timezone.utc)

    def snapshot(self, **fields):
        return AccountUsageSnapshot(desk.CLAUDE_PROVIDER, "claude_code_get_usage", self.observed, **fields)

    def test_route_reports_native_windows_and_preserves_snapshot_time(self):
        self.fetch.return_value = self.snapshot(windows=(
            AccountUsageWindow("Current week", 43, self.reset),
            AccountUsageWindow("Example model week", 81, self.reset),
            AccountUsageWindow("Unknown", None),
        ))
        with ExitStack() as stack:
            for name in ("kimi", "minimax", "nous", "codex", "antigravity"):
                stack.enter_context(patch.object(desk, f"fetch_{name}", return_value=None))
            app = FastAPI()
            app.include_router(desk.router, prefix="/api/plugins/quota-desk")
            with TestClient(app) as client:
                response = client.get("/api/plugins/quota-desk/usage")
        self.assertEqual(response.status_code, 200)
        self.fetch.assert_called_once_with(desk.CLAUDE_PROVIDER)
        row, = response.json()["providers"]
        self.assertEqual(row["source"], desk.CLAUDE_SOURCE)
        self.assertEqual(row["observed_at"], self.observed.isoformat())
        self.assertIsNone(row["unavailable"])
        self.assertEqual([(w["label"], w["remaining_percent"], w["reset_at"]) for w in row["windows"]], [
            ("Current week", 57, self.reset.isoformat()),
            ("Example model week", 19, self.reset.isoformat()),
        ])
        history = (self.cache / "history.jsonl").read_text().splitlines()
        self.assertEqual({json.loads(line)["p"] for line in history}, {desk.CLAUDE_HISTORY_ID})

    def test_missing_hook_does_not_reuse_legacy_login_snapshot(self):
        self.fetch.return_value = None
        (self.cache / "last-good.json").write_text(json.dumps({
            "claude": {"source": "Keychain (Claude Code)", "windows": [{"label": "old"}]},
        }))
        row = desk.fetch_claude()
        self.assertEqual(row["id"], "claude")
        self.assertTrue(row["unavailable"])
        self.assertIsNone(row["last_good"])
        self.fetch.assert_called_once_with(desk.CLAUDE_PROVIDER)

    def test_failure_keeps_native_snapshot_without_exposing_error_text(self):
        self.fetch.return_value = self.snapshot(windows=(AccountUsageWindow("Current week", 12),))
        desk.fetch_claude()
        private = "untrusted diagnostic must not escape"
        self.fetch.return_value = self.snapshot(unavailable_reason=private)
        row = desk.fetch_claude()
        self.assertNotIn(private, json.dumps(row))
        self.assertEqual(row["windows"], [])
        self.assertEqual(row["last_good"]["observed_at"], self.observed.isoformat())


if __name__ == "__main__":
    unittest.main()
