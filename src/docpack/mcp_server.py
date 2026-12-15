"""Zero-dependency JSON-RPC 2.0 stdio MCP (Model Context Protocol) server for docpack.

Works out of the box with Claude Desktop, Cursor, Claude Code, and Gemini CLI.
Optionally set `DOCPACK_ALLOWED_DIRS` (OS path-separator delimited) to sandbox file access.
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path
from typing import Any

from . import __version__
from .models import PackOptions
from .packer import convert_file, pack_directory
from .tokenizer import estimate_tokens

PROTOCOL_VERSION = "2024-11-05"

TOOLS_SPEC: list[dict[str, Any]] = [
    {
        "name": "convert_file",
        "description": (
            "Convert and clean a local document (PDF, DOCX, XLSX, PPTX, HTML, CSV, TXT) "
            "into token-optimized Markdown, stripping repeated headers/footers and broken line breaks."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "path": {"type": "string", "description": "Absolute or relative path to the local file."},
                "clean": {"type": "boolean", "default": True, "description": "Enable smart text cleaning."},
            },
            "required": ["path"],
        },
        "annotations": {
            "title": "Convert a local document to clean Markdown",
            "readOnlyHint": True,
            "destructiveHint": False,
            "idempotentHint": True,
            "openWorldHint": False,
        },
    },
    {
        "name": "pack_directory",
        "description": (
            "Recursively discover, clean, and pack all supported documents inside a local folder "
            "into Markdown, JSON, or XML, optionally split by a token budget."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "directory": {"type": "string", "description": "Path to the local directory."},
                "output_format": {
                    "type": "string",
                    "enum": ["markdown", "json", "xml"],
                    "default": "markdown",
                },
                "max_tokens": {
                    "type": "integer",
                    "description": "Optional max tokens per chunk.",
                },
                "recursive": {"type": "boolean", "default": True},
            },
            "required": ["directory"],
        },
        "annotations": {
            "title": "Pack a local directory into Markdown, JSON, or XML",
            "readOnlyHint": True,
            "destructiveHint": False,
            "idempotentHint": True,
            "openWorldHint": False,
        },
    },
    {
        "name": "estimate_tokens",
        "description": "Estimate LLM token count for any CJK or English text string offline.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "text": {"type": "string", "description": "Input text to count tokens for."},
            },
            "required": ["text"],
        },
        "annotations": {
            "title": "Estimate token count of text",
            "readOnlyHint": True,
            "destructiveHint": False,
            "idempotentHint": True,
            "openWorldHint": False,
        },
    },
]


def _validate_allowed_path(target: str) -> Path:
    """Enforce optional DOCPACK_ALLOWED_DIRS sandbox policy if configured."""
    resolved = Path(target).expanduser().resolve()
    allowed_env = os.environ.get("DOCPACK_ALLOWED_DIRS", "").strip()
    if not allowed_env:
        return resolved

    allowed_roots = [
        Path(p).expanduser().resolve()
        for p in allowed_env.split(os.pathsep)
        if p.strip()
    ]
    if not any(resolved.is_relative_to(root) for root in allowed_roots):
        raise PermissionError(f"Access denied: {resolved} is outside DOCPACK_ALLOWED_DIRS.")
    return resolved


def handle_tool_call(name: str, arguments: dict[str, Any]) -> dict[str, Any]:
    """Execute an MCP tool call and return an MCP-compliant tool result payload."""
    if not isinstance(arguments, dict):
        return {
            "content": [{"type": "text", "text": "Invalid arguments: expected JSON object."}],
            "isError": True,
        }

    try:
        if name == "convert_file":
            raw_path = arguments.get("path")
            if not isinstance(raw_path, str) or not raw_path.strip():
                raise ValueError("Missing required string parameter: path")
            safe_path = _validate_allowed_path(raw_path)
            doc = convert_file(
                safe_path,
                options=PackOptions(clean=bool(arguments.get("clean", True))),
            )
            return {
                "content": [
                    {
                        "type": "text",
                        "text": json.dumps(doc.to_dict(), ensure_ascii=False, indent=2),
                    }
                ],
                "isError": False,
            }

        if name == "pack_directory":
            raw_dir = arguments.get("directory")
            if not isinstance(raw_dir, str) or not raw_dir.strip():
                raise ValueError("Missing required string parameter: directory")
            safe_dir = _validate_allowed_path(raw_dir)
            max_tokens = arguments.get("max_tokens")
            if max_tokens is not None and (not isinstance(max_tokens, int) or max_tokens <= 0):
                raise ValueError("max_tokens must be a positive integer.")
            opts = PackOptions(
                output_format=str(arguments.get("output_format", "markdown")),
                max_tokens=max_tokens,
                recursive=bool(arguments.get("recursive", True)),
            )
            result = pack_directory(safe_dir, options=opts)
            return {
                "content": [
                    {
                        "type": "text",
                        "text": json.dumps(result.to_dict(), ensure_ascii=False, indent=2),
                    }
                ],
                "isError": False,
            }

        if name == "estimate_tokens":
            text = arguments.get("text", "")
            if not isinstance(text, str):
                raise ValueError("Parameter 'text' must be a string.")
            return {
                "content": [
                    {
                        "type": "text",
                        "text": json.dumps({"tokens": estimate_tokens(text)}, ensure_ascii=False),
                    }
                ],
                "isError": False,
            }

        return {
            "content": [{"type": "text", "text": f"Unknown tool: {name}"}],
            "isError": True,
        }
    except Exception as exc:  # noqa: BLE001
        return {
            "content": [{"type": "text", "text": f"Error executing {name}: {exc}"}],
            "isError": True,
        }


def handle_jsonrpc_message(message: Any) -> dict[str, Any] | None:
    """Process a single JSON-RPC 2.0 request and return a response dict (or None for notifications)."""
    if not isinstance(message, dict):
        return {
            "jsonrpc": "2.0",
            "id": None,
            "error": {"code": -32600, "message": "Invalid Request: expected JSON object."},
        }

    method = message.get("method")
    req_id = message.get("id")
    params = message.get("params") or {}

    if req_id is None:
        return None

    if method == "initialize":
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "result": {
                "protocolVersion": PROTOCOL_VERSION,
                "capabilities": {"tools": {}},
                "serverInfo": {"name": "docpack", "version": __version__},
            },
        }

    if method == "ping":
        return {"jsonrpc": "2.0", "id": req_id, "result": {}}

    if method == "tools/list":
        return {"jsonrpc": "2.0", "id": req_id, "result": {"tools": TOOLS_SPEC}}

    if method == "tools/call":
        if not isinstance(params, dict):
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "error": {"code": -32602, "message": "Invalid params."},
            }
        tool_name = str(params.get("name", ""))
        tool_args = params.get("arguments") or {}
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "result": handle_tool_call(tool_name, tool_args),
        }

    return {
        "jsonrpc": "2.0",
        "id": req_id,
        "error": {"code": -32601, "message": f"Method not found: {method}"},
    }


def run_stdio_server() -> None:
    """Run line-delimited JSON-RPC 2.0 loop over stdin/stdout."""
    for raw_line in sys.stdin:
        line = raw_line.strip()
        if not line:
            continue
        try:
            msg = json.loads(line)
        except json.JSONDecodeError as exc:
            err = {
                "jsonrpc": "2.0",
                "id": None,
                "error": {"code": -32700, "message": f"Parse error: {exc}"},
            }
            sys.stdout.write(json.dumps(err) + "\n")
            sys.stdout.flush()
            continue

        resp = handle_jsonrpc_message(msg)
        if resp is not None:
            sys.stdout.write(json.dumps(resp, ensure_ascii=False) + "\n")
            sys.stdout.flush()
