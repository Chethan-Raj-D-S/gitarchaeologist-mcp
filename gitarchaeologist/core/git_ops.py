"""Native Git operations wrapper optimized for low-latency offline intelligence."""
from __future__ import annotations

import os
import re
import subprocess
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from gitarchaeologist.core.models import CommitInfo, WorkingTreeSummary, ChurnHotspot


class GitOperations:
    """Encapsulates local Git CLI interactions with zero external dependencies."""

    def __init__(self, repo_dir: Optional[str] = None):
        self.repo_dir = Path(repo_dir).resolve() if repo_dir else Path.cwd().resolve()
        self._root = self._find_repo_root()

    def _find_repo_root(self) -> Path:
        """Find the root directory containing .git."""
        curr = self.repo_dir
        while curr != curr.parent:
            if (curr / ".git").exists():
                return curr
            curr = curr.parent
        return self.repo_dir

    def _run_git(self, args: List[str]) -> Tuple[int, str, str]:
        """Execute a git command within the target repo."""
        try:
            res = subprocess.run(
                ["git"] + args,
                cwd=str(self._root),
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                encoding="utf-8",
                errors="replace",
                check=False,
            )
            return res.returncode, res.stdout.strip(), res.stderr.strip()
        except FileNotFoundError:
            return 1, "", "git executable not found on host system."
        except Exception as e:
            return 1, "", str(e)

    def is_git_repository(self) -> bool:
        code, out, _ = self._run_git(["rev-parse", "--is-inside-work-tree"])
        return code == 0 and out == "true"

    def get_current_branch(self) -> str:
        code, out, _ = self._run_git(["rev-parse", "--abbrev-ref", "HEAD"])
        return out if code == 0 else "unknown"

    def get_working_tree_summary(self, max_diff_chars: int = 1500) -> WorkingTreeSummary:
        """Analyze current staged, unstaged, and untracked changes."""
        code, out, _ = self._run_git(["status", "--porcelain"])
        branch = self.get_current_branch()

        staged: List[str] = []
        unstaged: List[str] = []
        untracked: List[str] = []

        if code == 0 and out:
            for line in out.splitlines():
                if len(line) < 3:
                    continue
                index_stat = line[0]
                work_stat = line[1]
                path = line[3:].strip()

                if index_stat in ("M", "A", "D", "R"):
                    staged.append(path)
                if work_stat in ("M", "D"):
                    unstaged.append(path)
                if index_stat == "?" and work_stat == "?":
                    untracked.append(path)

        # Get diff stats
        _, diff_stat, _ = self._run_git(["diff", "--shortstat"])
        _, staged_diff_stat, _ = self._run_git(["diff", "--cached", "--shortstat"])

        # Fetch bounded diff preview
        _, raw_diff, _ = self._run_git(["diff", "HEAD"])
        diff_preview = raw_diff[:max_diff_chars]
        if len(raw_diff) > max_diff_chars:
            diff_preview += f"\n... [Diff truncated: total {len(raw_diff)} chars]"

        is_clean = len(staged) == 0 and len(unstaged) == 0 and len(untracked) == 0

        summary_parts = [
            f"Branch: {branch} (Status: {'Clean' if is_clean else 'Dirty Working Tree'})",
            f"• Staged files: {len(staged)} ({', '.join(staged[:5]) if staged else 'none'})",
            f"• Unstaged files: {len(unstaged)} ({', '.join(unstaged[:5]) if unstaged else 'none'})",
            f"• Untracked files: {len(untracked)} ({', '.join(untracked[:5]) if untracked else 'none'})",
        ]
        if diff_stat:
            summary_parts.append(f"• Working tree changes: {diff_stat}")
        if staged_diff_stat:
            summary_parts.append(f"• Staged changes: {staged_diff_stat}")

        return WorkingTreeSummary(
            branch=branch,
            is_clean=is_clean,
            staged_files=staged,
            unstaged_files=unstaged,
            untracked_files=untracked,
            diff_stats={"unstaged": diff_stat, "staged": staged_diff_stat},
            summary_text="\n".join(summary_parts),
        )

    def get_file_commits(self, file_path: str, limit: int = 10) -> List[CommitInfo]:
        """Retrieve historical commits for a specific file."""
        fmt = "%H%x1f%an%x1f%ae%x1f%ad%x1f%s"
        code, out, _ = self._run_git([
            "log",
            f"-n{limit}",
            f"--format={fmt}",
            "--date=short",
            "--",
            file_path,
        ])
        if code != 0 or not out:
            return []

        commits = []
        for line in out.splitlines():
            parts = line.split("\x1f")
            if len(parts) >= 5:
                commits.append(
                    CommitInfo(
                        sha=parts[0][:8],
                        author=parts[1],
                        email=parts[2],
                        date=parts[3],
                        message=parts[4],
                        files_changed=[file_path],
                    )
                )
        return commits

    def get_blame_lines(self, file_path: str, start_line: int, end_line: int) -> List[Dict[str, Any]]:
        """Extract porcelain blame data for a given line range."""
        args = ["blame", "-L", f"{start_line},{end_line}", "--porcelain", "--", file_path]
        code, out, _ = self._run_git(args)
        if code != 0 or not out:
            return []

        blame_entries = []
        current_sha = ""
        current_author = ""
        current_date = ""

        for line in out.splitlines():
            # First line of block: <sha> <orig_line> <final_line> [<group_lines>]
            match = re.match(r"^([0-9a-f]{40})\s+(\d+)\s+(\d+)", line)
            if match:
                current_sha = match.group(1)[:8]
            elif line.startswith("author "):
                current_author = line[7:]
            elif line.startswith("author-time "):
                # Epoch timestamp
                try:
                    import datetime
                    ts = int(line[12:])
                    current_date = datetime.datetime.fromtimestamp(ts).strftime("%Y-%m-%d")
                except Exception:
                    current_date = "unknown"
            elif line.startswith("\t"):
                # Source line content
                blame_entries.append({
                    "sha": current_sha,
                    "author": current_author,
                    "date": current_date,
                    "content": line[1:],
                })
        return blame_entries

    def get_churn_hotspots(self, top_k: int = 10, max_commits: int = 50) -> List[ChurnHotspot]:
        """Compute file churn rates over recent commit history."""
        code, out, _ = self._run_git([
            "log",
            f"-n{max_commits}",
            "--numstat",
            "--pretty=format:COMMIT_MARKER",
        ])
        if code != 0 or not out:
            return []

        stats: Dict[str, Dict[str, int]] = {}

        for line in out.splitlines():
            if line == "COMMIT_MARKER" or not line.strip():
                continue
            parts = line.split("\t")
            if len(parts) == 3:
                insertions_str, deletions_str, file_name = parts
                if insertions_str == "-" or deletions_str == "-":
                    continue  # binary file
                try:
                    ins = int(insertions_str)
                    dels = int(deletions_str)
                except ValueError:
                    continue

                if file_name not in stats:
                    stats[file_name] = {"commits": 0, "ins": 0, "dels": 0}
                stats[file_name]["commits"] += 1
                stats[file_name]["ins"] += ins
                stats[file_name]["dels"] += dels

        sorted_files = sorted(
            stats.items(),
            key=lambda x: (x[1]["commits"] * 2 + (x[1]["ins"] + x[1]["dels"]) // 10),
            reverse=True,
        )

        hotspots = []
        for rank, (file_path, data) in enumerate(sorted_files[:top_k], 1):
            total_churn = data["ins"] + data["dels"]
            risk = "CRITICAL" if data["commits"] >= 10 else ("HIGH" if data["commits"] >= 5 else "MEDIUM")
            hotspots.append(
                ChurnHotspot(
                    file_path=file_path,
                    commit_count=data["commits"],
                    insertions=data["ins"],
                    deletions=data["dels"],
                    total_churn=total_churn,
                    churn_rank=rank,
                    risk_assessment=f"{risk}: High modification velocity indicates architectural hotspot.",
                )
            )
        return hotspots
