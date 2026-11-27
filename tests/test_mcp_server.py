"""Integration tests for GitArchaeologist JSON-RPC stdio MCP Server."""
import json
import pytest
from gitarchaeologist.mcp.server import GitArchaeologistServer


@pytest.mark.asyncio
async def test_mcp_initialize(mock_git_repo):
    server = GitArchaeologistServer(str(mock_git_repo))
    req = {
        "jsonrpc": "2.0",
        "id": "1",
        "method": "initialize",
        "params": {
            "protocolVersion": "2024-11-05",
            "capabilities": {},
            "clientInfo": {"name": "test-client", "version": "1.0"},
        },
    }
    resp = await server.handle_message(req)
    assert resp["id"] == "1"
    assert resp["result"]["serverInfo"]["name"] == "gitarchaeologist-mcp-server"
    assert "tools" in resp["result"]["capabilities"]


@pytest.mark.asyncio
async def test_mcp_tools_list(mock_git_repo):
    server = GitArchaeologistServer(str(mock_git_repo))
    req = {"jsonrpc": "2.0", "id": "2", "method": "tools/list"}
    resp = await server.handle_message(req)
    assert resp["id"] == "2"
    tools = resp["result"]["tools"]
    tool_names = [t["name"] for t in tools]

    assert "git_blast_radius" in tool_names
    assert "git_semantic_blame" in tool_names
    assert "git_churn_hotspots" in tool_names
    assert "git_working_tree_status" in tool_names
    assert "git_commit_archaeology" in tool_names


@pytest.mark.asyncio
async def test_mcp_call_blast_radius(mock_git_repo):
    server = GitArchaeologistServer(str(mock_git_repo))
    req = {
        "jsonrpc": "2.0",
        "id": "3",
        "method": "tools/call",
        "params": {
            "name": "git_blast_radius",
            "arguments": {"target": "compute_hash"},
        },
    }
    resp = await server.handle_message(req)
    assert resp["id"] == "3"
    assert resp["result"]["isError"] is False
    text = resp["result"]["content"][0]["text"]
    data = json.loads(text)
    assert data["changed_target"] == "compute_hash"
    assert "module_b.py" in data["impacted_files"]


@pytest.mark.asyncio
async def test_mcp_call_working_tree_status(mock_git_repo):
    server = GitArchaeologistServer(str(mock_git_repo))
    req = {
        "jsonrpc": "2.0",
        "id": "4",
        "method": "tools/call",
        "params": {"name": "git_working_tree_status", "arguments": {}},
    }
    resp = await server.handle_message(req)
    assert resp["id"] == "4"
    assert resp["result"]["isError"] is False
    text = resp["result"]["content"][0]["text"]
    data = json.loads(text)
    assert data["branch"] == "main"
    assert data["is_clean"] is True


@pytest.mark.asyncio
async def test_mcp_call_unknown_tool(mock_git_repo):
    server = GitArchaeologistServer(str(mock_git_repo))
    req = {
        "jsonrpc": "2.0",
        "id": "5",
        "method": "tools/call",
        "params": {"name": "unknown_tool", "arguments": {}},
    }
    resp = await server.handle_message(req)
    assert resp["id"] == "5"
    assert resp["result"]["isError"] is True
    assert "not found" in resp["result"]["content"][0]["text"]
