"""Standard JSON-RPC 2.0 stdio MCP Server for GitArchaeologist.

Enables 100% offline git graph intelligence, AST blast-radius calculation,
and semantic author blame for Claude Code, Cursor, Windsurf, Copilot, and Antigravity.
"""
from __future__ import annotations

import asyncio
import json
import logging
import sys
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

from gitarchaeologist.core.ast_analyzer import AstAnalyzer
from gitarchaeologist.core.git_ops import GitOperations
from gitarchaeologist.mcp.protocol import ToolDefinition, ToolInputSchema, ToolResult, ToolContentItem

logging.basicConfig(
    stream=sys.stderr,
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("gitarchaeologist.mcp.server")


class GitArchaeologistServer:
    """Stdio Model Context Protocol (MCP) Server for offline Git & AST analysis."""

    def __init__(self, repo_dir: Optional[str] = None):
        self.git_ops = GitOperations(repo_dir)
        self.analyzer = AstAnalyzer(self.git_ops._root)
        self.tools: Dict[str, Dict[str, Any]] = {}
        self._register_tools()

    def _register_tools(self):
        """Define and register the flagship offline tools."""

        # 1. git_blast_radius
        self.tools["git_blast_radius"] = {
            "definition": ToolDefinition(
                name="git_blast_radius",
                description=(
                    "Calculates the architectural blast radius of modifying a target file or symbol. "
                    "Performs offline AST traversal across the repository to identify direct and indirect "
                    "callers, affected downstream files, and quantitative risk ratings."
                ),
                inputSchema=ToolInputSchema(
                    properties={
                        "target": {
                            "type": "string",
                            "description": "Path to the file or name of the symbol (function/class) being modified.",
                        }
                    },
                    required=["target"],
                ),
            ),
            "handler": self._handle_blast_radius,
        }

        # 2. git_semantic_blame
        self.tools["git_semantic_blame"] = {
            "definition": ToolDefinition(
                name="git_semantic_blame",
                description=(
                    "Performs AST-scoped semantic blame on a specific function or class. Unlike raw git blame, "
                    "this maps the exact line bounds of the symbol and traces original creator, latest modifier, "
                    "and author distribution without whitespace/formatting noise."
                ),
                inputSchema=ToolInputSchema(
                    properties={
                        "file_path": {
                            "type": "string",
                            "description": "Relative path to the Python source file.",
                        },
                        "symbol_name": {
                            "type": "string",
                            "description": "Name of the function, async function, or class to inspect.",
                        },
                    },
                    required=["file_path", "symbol_name"],
                ),
            ),
            "handler": self._handle_semantic_blame,
        }

        # 3. git_churn_hotspots
        self.tools["git_churn_hotspots"] = {
            "definition": ToolDefinition(
                name="git_churn_hotspots",
                description=(
                    "Identifies repository churn hotspots by analyzing commit frequency and modification "
                    "velocity over recent commits. Highlights architectural instability and bug-prone areas."
                ),
                inputSchema=ToolInputSchema(
                    properties={
                        "top_k": {
                            "type": "integer",
                            "description": "Number of top churned files to return (default: 10).",
                        },
                        "max_commits": {
                            "type": "integer",
                            "description": "Number of historical commits to analyze (default: 50).",
                        },
                    },
                    required=[],
                ),
            ),
            "handler": self._handle_churn_hotspots,
        }

        # 4. git_working_tree_status
        self.tools["git_working_tree_status"] = {
            "definition": ToolDefinition(
                name="git_working_tree_status",
                description=(
                    "Provides a token-bounded summary of current working tree changes, including staged, "
                    "unstaged, and untracked files, active branch, and truncated diff stats to prevent LLM context exhaustion."
                ),
                inputSchema=ToolInputSchema(
                    properties={
                        "max_diff_chars": {
                            "type": "integer",
                            "description": "Maximum characters of diff output to return before truncating (default: 1500).",
                        }
                    },
                    required=[],
                ),
            ),
            "handler": self._handle_working_tree_status,
        }

        # 5. git_commit_archaeology
        self.tools["git_commit_archaeology"] = {
            "definition": ToolDefinition(
                name="git_commit_archaeology",
                description=(
                    "Extracts the chronological commit history and author intent for a target file, "
                    "revealing historical design rationale, bug fixes, and evolutionary context."
                ),
                inputSchema=ToolInputSchema(
                    properties={
                        "file_path": {
                            "type": "string",
                            "description": "Relative path to the file whose history to audit.",
                        },
                        "limit": {
                            "type": "integer",
                            "description": "Maximum number of commits to retrieve (default: 10).",
                        },
                    },
                    required=["file_path"],
                ),
            ),
            "handler": self._handle_commit_archaeology,
        }

    # Tool Handlers
    def _handle_blast_radius(self, args: Dict[str, Any]) -> str:
        target = args.get("target", "").strip()
        if not target:
            return "Error: Missing required parameter 'target'."
        report = self.analyzer.calculate_blast_radius(target)
        return json.dumps(report.model_dump(), indent=2)

    def _handle_semantic_blame(self, args: Dict[str, Any]) -> str:
        file_path = args.get("file_path", "").strip()
        symbol_name = args.get("symbol_name", "").strip()
        if not file_path or not symbol_name:
            return "Error: Both 'file_path' and 'symbol_name' are required."

        report = self.analyzer.semantic_blame(file_path, symbol_name, self.git_ops)
        if not report:
            return f"Error: Symbol '{symbol_name}' not found in '{file_path}'."
        return json.dumps(report.model_dump(), indent=2)

    def _handle_churn_hotspots(self, args: Dict[str, Any]) -> str:
        top_k = int(args.get("top_k", 10))
        max_commits = int(args.get("max_commits", 50))
        hotspots = self.git_ops.get_churn_hotspots(top_k=top_k, max_commits=max_commits)
        return json.dumps([h.model_dump() for h in hotspots], indent=2)

    def _handle_working_tree_status(self, args: Dict[str, Any]) -> str:
        max_chars = int(args.get("max_diff_chars", 1500))
        summary = self.git_ops.get_working_tree_summary(max_diff_chars=max_chars)
        return json.dumps(summary.model_dump(), indent=2)

    def _handle_commit_archaeology(self, args: Dict[str, Any]) -> str:
        file_path = args.get("file_path", "").strip()
        limit = int(args.get("limit", 10))
        if not file_path:
            return "Error: Missing required parameter 'file_path'."
        commits = self.git_ops.get_file_commits(file_path, limit=limit)
        return json.dumps([c.model_dump() for c in commits], indent=2)

    async def handle_message(self, request: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """Process incoming JSON-RPC 2.0 messages."""
        req_id = request.get("id")
        method = request.get("method")
        params = request.get("params", {})

        if method == "initialize":
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {
                    "protocolVersion": "2024-11-05",
                    "capabilities": {"tools": {"listChanged": False}},
                    "serverInfo": {
                        "name": "gitarchaeologist-mcp-server",
                        "version": "0.1.0",
                        "author": "Chethan Raj D S",
                    },
                },
            }

        elif method == "notifications/initialized":
            logger.info("Client MCP initialization complete.")
            return None

        elif method == "tools/list":
            tools_list = []
            for t in self.tools.values():
                defn: ToolDefinition = t["definition"]
                tools_list.append({
                    "name": defn.name,
                    "description": defn.description,
                    "inputSchema": defn.inputSchema.model_dump(),
                })
            return {"jsonrpc": "2.0", "id": req_id, "result": {"tools": tools_list}}

        elif method == "tools/call":
            tool_name = params.get("name")
            tool_args = params.get("arguments", {})

            if tool_name not in self.tools:
                return {
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "result": {
                        "content": [{"type": "text", "text": f"Error: Tool '{tool_name}' not found."}],
                        "isError": True,
                    },
                }

            handler = self.tools[tool_name]["handler"]
            try:
                output = handler(tool_args)
                is_err = output.startswith("Error:")
                return {
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "result": {
                        "content": [{"type": "text", "text": output}],
                        "isError": is_err,
                    },
                }
            except Exception as e:
                logger.error("Error executing %s: %s", tool_name, e, exc_info=True)
                return {
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "result": {
                        "content": [{"type": "text", "text": f"Execution Exception: {str(e)}"}],
                        "isError": True,
                    },
                }

        elif method == "ping":
            return {"jsonrpc": "2.0", "id": req_id, "result": {}}

        else:
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "error": {
                    "code": -32601,
                    "message": f"Method '{method}' not implemented in GitArchaeologist MCP.",
                },
            }

    async def run_stdio(self):
        """Read standard input JSON-RPC requests and write to standard output."""
        logger.info("GitArchaeologist MCP stdio server started. Listening for requests...")
        loop = asyncio.get_running_loop()
        reader = asyncio.StreamReader()
        protocol = asyncio.StreamReaderProtocol(reader)
        await loop.connect_read_pipe(lambda: protocol, sys.stdin)

        while True:
            line_bytes = await reader.readline()
            if not line_bytes:
                break
            line = line_bytes.decode("utf-8").strip()
            if not line:
                continue

            try:
                payload = json.loads(line)
                response = await self.handle_message(payload)
                if response is not None:
                    sys.stdout.write(json.dumps(response) + "\n")
                    sys.stdout.flush()
            except json.JSONDecodeError as err:
                err_resp = {
                    "jsonrpc": "2.0",
                    "id": None,
                    "error": {"code": -32700, "message": f"Parse error: {str(err)}"},
                }
                sys.stdout.write(json.dumps(err_resp) + "\n")
                sys.stdout.flush()
            except Exception as exc:
                logger.error("Fatal stdio error: %s", exc, exc_info=True)


def main():
    server = GitArchaeologistServer()
    asyncio.run(server.run_stdio())


if __name__ == "__main__":
    main()
