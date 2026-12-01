#!/usr/bin/env python3
"""Run the non-mutating Revit MCP connection probe through Windows SSH."""

from __future__ import annotations

import argparse
import json
import queue
import subprocess
import threading
import time
from typing import Any, Dict, List, Optional


READ_ONLY_PROBES = (
    {"name": "get_current_view_info", "arguments": {}},
    {"name": "analyze_model_statistics", "arguments": {"includeDetailedTypes": False}},
)


def ssh_command(user: str, host: str) -> List[str]:
    return [
        "ssh", "-T", "-l", user, host,
        'cmd.exe /d /s /c "npx -y mcp-server-for-revit"',
    ]


def send(process: subprocess.Popen, message: Dict[str, Any]) -> None:
    assert process.stdin is not None
    process.stdin.write(json.dumps(message) + "\n")
    process.stdin.flush()


def _read_stdout(stream: Any, received: "queue.Queue[str]") -> None:
    """Forward JSON-RPC stdout without letting a blocking readline defeat timeout."""
    for line in iter(stream.readline, ""):
        received.put(line)


def response_for(
    received: "queue.Queue[str]", request_id: int, timeout: int
) -> Dict[str, Any]:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        try:
            line = received.get(timeout=min(1, max(0.1, deadline - time.monotonic())))
        except queue.Empty:
            continue
        try:
            message = json.loads(line)
        except json.JSONDecodeError:
            continue
        if not isinstance(message, dict):
            continue
        if message.get("id") == request_id:
            return message
        # Ignore unrelated replies and server notifications while waiting.
    raise TimeoutError(f"MCP request {request_id} timed out after {timeout}s")


def response_error(response: Dict[str, Any], request_id: int) -> Optional[str]:
    response_id = response.get("id")
    if type(response_id) is not int or response_id != request_id:
        return f"MCP request {request_id} returned a response with an invalid id"
    if response.get("jsonrpc") != "2.0":
        return f"MCP request {request_id} returned an invalid JSON-RPC version"
    has_result = "result" in response
    has_error = "error" in response
    if has_result == has_error:
        return f"MCP request {request_id} must contain exactly one of result or error"
    if has_error:
        error = response.get("error")
        if isinstance(error, dict):
            detail = error.get("message")
            if isinstance(detail, str) and detail:
                return f"MCP request {request_id} failed: {detail}"
        return f"MCP request {request_id} returned a JSON-RPC error"
    if not isinstance(response.get("result"), dict):
        return f"MCP request {request_id} returned a malformed result"
    return None


def initialization_error(response: Dict[str, Any]) -> Optional[str]:
    error = response_error(response, 1)
    if error:
        return error
    result = response["result"]
    if not isinstance(result.get("protocolVersion"), str) or not result["protocolVersion"].strip():
        return "MCP initialization returned no valid protocolVersion"
    if not isinstance(result.get("capabilities"), dict):
        return "MCP initialization returned malformed capabilities"
    if not isinstance(result.get("serverInfo"), dict):
        return "MCP initialization returned malformed serverInfo"
    return None


def probe_error(response: Dict[str, Any], request_id: int) -> Optional[str]:
    error = response_error(response, request_id)
    if error:
        return error
    result = response["result"]
    if "isError" in result and not isinstance(result["isError"], bool):
        return f"MCP tool request {request_id} returned a malformed isError value"
    if result.get("isError") is True:
        return f"MCP tool request {request_id} reported isError=true"
    content = result.get("content")
    if not isinstance(content, list) or not content:
        return f"MCP tool request {request_id} returned no content"
    return None


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="只读验证 Windows Revit MCP 链路")
    parser.add_argument("--host", required=True, help="当前 Windows Revit 主机的 SSH 地址")
    parser.add_argument("--user", required=True, help="当前主机的 SSH 登录账号")
    parser.add_argument("--timeout", type=int, default=90)
    args = parser.parse_args(argv)

    process = subprocess.Popen(
        ssh_command(args.user, args.host), text=True,
        stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        encoding="utf-8", errors="replace",
    )
    responses: Dict[Any, Any] = {}
    received: "queue.Queue[str]" = queue.Queue()
    assert process.stdout is not None
    reader = threading.Thread(target=_read_stdout, args=(process.stdout, received), daemon=True)
    reader.start()
    stderr = ""
    success_count = 0
    try:
        send(process, {
            "jsonrpc": "2.0", "id": 1, "method": "initialize",
            "params": {"protocolVersion": "2025-03-26", "capabilities": {},
                       "clientInfo": {"name": "architecture-design-smoke", "version": "1"}},
        })
        responses[1] = response_for(received, 1, args.timeout)
        init_error = initialization_error(responses[1])
        if init_error:
            responses["error"] = init_error
        else:
            send(process, {"jsonrpc": "2.0", "method": "notifications/initialized", "params": {}})
            for index, probe in enumerate(READ_ONLY_PROBES, 2):
                try:
                    send(process, {
                        "jsonrpc": "2.0", "id": index,
                        "method": "tools/call", "params": probe,
                    })
                    responses[index] = response_for(received, index, args.timeout)
                except (OSError, TimeoutError) as exc:
                    responses[index] = {"error": str(exc)}
                    responses.setdefault("error", str(exc))
                    break

                error = probe_error(responses[index], index)
                if error:
                    responses.setdefault("error", error)
                else:
                    success_count += 1
    except (OSError, TimeoutError) as exc:
        responses["error"] = str(exc)
    finally:
        process.terminate()
        try:
            _stdout, stderr = process.communicate(timeout=8)
        except subprocess.TimeoutExpired:
            process.kill()
            _stdout, stderr = process.communicate()

    payload = {"host": args.host, "user": args.user, "read_only": True,
               "responses": responses, "server_stderr": (stderr or "").strip()}
    print(json.dumps(payload, ensure_ascii=False, indent=2))
    return 0 if success_count == len(READ_ONLY_PROBES) else 1


if __name__ == "__main__":
    raise SystemExit(main())
