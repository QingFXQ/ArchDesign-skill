#!/usr/bin/env python3
"""Regression checks for the read-only Revit MCP smoke runner."""

import importlib.util
import io
import json
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock


SCRIPT = Path(__file__).with_name("smoke_revit_mcp.py")
SPEC = importlib.util.spec_from_file_location("smoke_revit_mcp", SCRIPT)
smoke = importlib.util.module_from_spec(SPEC)
assert SPEC and SPEC.loader
SPEC.loader.exec_module(smoke)


class SmokeContractTests(unittest.TestCase):
    def test_read_only_probe_sequence_never_contains_model_writes(self):
        names = [item["name"] for item in smoke.READ_ONLY_PROBES]
        self.assertEqual(names, ["get_current_view_info", "analyze_model_statistics"])
        self.assertFalse(any(name.startswith("create_") or name.startswith("delete_") for name in names))

    def test_ssh_command_targets_windows_side_mcp_server(self):
        command = smoke.ssh_command("tester", "192.0.2.10")
        self.assertEqual(command[:5], ["ssh", "-T", "-l", "tester", "192.0.2.10"])
        self.assertIn("npx -y mcp-server-for-revit", command[-1])

    def _run_with_responses(self, responses):
        writes = []
        process = mock.Mock()
        process.stdin.write.side_effect = writes.append
        process.stdout = io.StringIO("".join(json.dumps(item) + "\n" for item in responses))
        process.communicate.return_value = ("", "")

        output = io.StringIO()
        argv = ["--host", "192.0.2.10", "--user", "tester", "--timeout", "1"]
        with mock.patch.object(smoke.subprocess, "Popen", return_value=process), \
                redirect_stdout(output):
            exit_code = smoke.main(argv)

        requests = [
            json.loads(line)
            for chunk in writes
            for line in chunk.splitlines()
            if line.strip()
        ]
        payload = json.loads(output.getvalue())
        process.terminate.assert_called_once()
        process.communicate.assert_called_once_with(timeout=8)
        return exit_code, requests, payload

    @staticmethod
    def _initialize_response():
        return {
            "jsonrpc": "2.0",
            "id": 1,
            "result": {
                "protocolVersion": "2024-11-05",
                "capabilities": {},
                "serverInfo": {"name": "test-server", "version": "1.0"},
            },
        }

    @staticmethod
    def _tool_response(request_id, text, is_error=False):
        result = {"content": [{"type": "text", "text": text}]}
        if is_error:
            result["isError"] = True
        return {"jsonrpc": "2.0", "id": request_id, "result": result}

    def _assert_request_sequence(self, requests, tool_names):
        self.assertEqual(
            [(request.get("method"), request.get("id")) for request in requests],
            [
                ("initialize", 1),
                ("notifications/initialized", None),
                ("tools/call", 2),
                ("tools/call", 3),
            ],
        )
        self.assertEqual(
            [request["params"]["name"] for request in requests if request.get("method") == "tools/call"],
            tool_names,
        )

    def test_initialize_json_rpc_error_stops_before_initialized_notification_and_tool_calls(self):
        exit_code, requests, payload = self._run_with_responses([
            {
                "jsonrpc": "2.0",
                "id": 1,
                "error": {"code": -32000, "message": "initialize failed"},
            },
        ])

        self.assertEqual(exit_code, 1)
        self.assertEqual([(request.get("method"), request.get("id")) for request in requests], [("initialize", 1)])
        self.assertIn("initialize failed", json.dumps(payload))

    def test_tool_error_with_nonempty_content_returns_one_even_when_other_tool_succeeds(self):
        exit_code, requests, payload = self._run_with_responses([
            self._initialize_response(),
            self._tool_response(2, "current view operation failed", is_error=True),
            self._tool_response(3, "model statistics"),
        ])

        self.assertEqual(exit_code, 1)
        self._assert_request_sequence(requests, ["get_current_view_info", "analyze_model_statistics"])
        self.assertTrue(payload["responses"]["2"]["result"]["isError"])
        self.assertIn("model statistics", json.dumps(payload))

    def test_initialize_and_two_nonempty_successful_tool_replies_return_zero(self):
        exit_code, requests, payload = self._run_with_responses([
            self._initialize_response(),
            self._tool_response(2, "current view details"),
            self._tool_response(3, "model statistics"),
        ])

        self.assertEqual(exit_code, 0)
        self._assert_request_sequence(requests, ["get_current_view_info", "analyze_model_statistics"])
        self.assertIn("current view details", json.dumps(payload))
        self.assertIn("model statistics", json.dumps(payload))


if __name__ == "__main__":
    unittest.main()
