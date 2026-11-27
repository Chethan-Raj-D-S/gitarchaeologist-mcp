---
name: gitarchaeologist-mcp
description: "100% Offline Git Graph & AST Blast-Radius Intelligence MCP Server. Gives AI coding agents topological impact analysis, AST-scoped semantic blame, file churn velocity metrics, and token-bounded working tree diffs directly from local .git trees."
version: 1.0.0
author: Chethan Raj D S <chethanraj.d.s@gmail.com>
license: Apache-2.0
repository: https://github.com/Chethan-Raj-D-S/gitarchaeologist-mcp
tags:
  - mcp
  - git
  - ast
  - blast-radius
  - code-intelligence
  - offline
  - air-gapped
  - claude-code
  - cursor
---

# GitArchaeologist-MCP: Offline Git & AST Intelligence Skill

GitArchaeologist-MCP is a 100% offline, zero-network Model Context Protocol (MCP) server designed to arm AI coding agents with deep structural intelligence about codebases before they propose or apply edits.

Compatible with **Claude Code**, **Cursor**, **Windsurf**, **GitHub Copilot**, **Antigravity**, and any standard MCP client.

---

## 1. When to Use This Skill

Activate this skill whenever:
1. **Refactoring or Modifying Shared Functions/Classes:** Before changing an existing function signature, method, or class, invoke `git_blast_radius` to calculate which other files and functions call it.
2. **Investigating Regressions or Code Intent:** When encountering legacy, confusing, or undocumented code, invoke `git_semantic_blame` or `git_commit_archaeology` to understand why it was built, who owns it, and the commit rationale behind it.
3. **Assessing Refactoring Risk:** When planning architectural upgrades, invoke `git_churn_hotspots` to identify modules with high modification velocity and bug risk.
4. **Inspecting Working Tree Without Context Blowout:** When checking git status or uncommitted changes, invoke `git_working_tree_status` to receive token-bounded diffs that protect your context window.
5. **Air-Gapped / Zero-Trust Environments:** When working on proprietary enterprise repositories where external network connections or cloud embeddings are strictly prohibited.

---

## 2. Available MCP Tools & Schemas

### 1. `git_blast_radius`
Calculates the architectural blast radius of modifying a target file or symbol.
* **Parameters:**
  * `target` (*string*, required): Relative file path (e.g. `auth/token.py`) or symbol name (e.g. `verify_session_token`).
* **Output:**
  * `risk_level`: `LOW`, `MEDIUM`, `HIGH`, or `CRITICAL`.
  * `risk_score`: Quantitative rating (`0.0` to `10.0`).
  * `direct_callers`: List of exact call sites (file, line number, enclosing function, code snippet).
  * `impacted_files`: Downstream files that require regression testing.
  * `recommendations`: Concrete advice on backward compatibility and testing targets.

### 2. `git_semantic_blame`
Performs AST-scoped semantic blame on a specific function or class.
* **Parameters:**
  * `file_path` (*string*, required): Relative path to the Python file.
  * `symbol_name` (*string*, required): Target function or class name.
* **Output:**
  * `primary_author`: Author with the largest code contribution to this symbol.
  * `original_commit_sha` & `original_commit_date`: When and where the symbol was created.
  * `last_commit_sha` & `last_commit_date`: Latest functional edit.
  * `contributing_authors`: All contributors who have touched this symbol.

### 3. `git_churn_hotspots`
Identifies repository churn hotspots by analyzing commit frequency and modification velocity.
* **Parameters:**
  * `top_k` (*integer*, optional, default: `10`): Number of files to return.
  * `max_commits` (*integer*, optional, default: `50`): Depth of git history to analyze.
* **Output:**
  * Ranked list of files with commit counts, insertions, deletions, and risk assessments.

### 4. `git_working_tree_status`
Returns a token-bounded summary of staged, unstaged, and untracked changes.
* **Parameters:**
  * `max_diff_chars` (*integer*, optional, default: `1500`): Maximum characters of diff before truncation.
* **Output:**
  * `branch`: Current active branch.
  * `is_clean`: Boolean clean status.
  * `staged_files`, `unstaged_files`, `untracked_files`.
  * `summary_text`: Compact, human-readable summary.

### 5. `git_commit_archaeology`
Extracts chronological commit history and author intent for a target file.
* **Parameters:**
  * `file_path` (*string*, required): Relative file path.
  * `limit` (*integer*, optional, default: `10`): Number of historical commits.
* **Output:**
  * List of commits with SHA, author, date, and commit message.

---

## 3. Best Practices for AI Agents

1. **Pre-Flight Blast Radius Check:** Always call `git_blast_radius` before renaming or refactoring any public function. If the risk level is `HIGH` or `CRITICAL`, preserve the original function as a deprecated wrapper calling the new implementation.
2. **Token Preservation:** Prefer `git_working_tree_status` over running shell `git diff` to ensure you never overflow the context window on large branch diffs.
3. **Verify Downstream Callers:** When `git_blast_radius` reports impacted files, verify each caller site and update their arguments accordingly before reporting completion to the user.

---

## 4. Setup & Stdio Server Launch

### Standard Configuration:
```json
{
  "mcpServers": {
    "gitarchaeologist": {
      "command": "python",
      "args": ["-m", "gitarchaeologist.mcp.server"],
      "cwd": "/path/to/target/repository"
    }
  }
}
```

---

## 5. Security & Isolation Guarantee

* **Zero Network Traffic:** Opens no sockets, binds to no ports, and makes zero HTTP/HTTPS requests.
* **Read-Only Inspection:** Never executes mutating git commands (`git reset`, `git checkout`, `git commit`). All operations are strictly read-only.
* **Process Boundary:** Communicates purely over JSON-RPC 2.0 stdio pipes.
