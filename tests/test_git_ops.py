"""Unit tests for native Git operations."""
import subprocess
from gitarchaeologist.core.git_ops import GitOperations


def test_git_repo_detection(mock_git_repo):
    ops = GitOperations(str(mock_git_repo))
    assert ops.is_git_repository() is True
    assert ops.get_current_branch() == "main"


def test_working_tree_clean(mock_git_repo):
    ops = GitOperations(str(mock_git_repo))
    summary = ops.get_working_tree_summary()
    assert summary.is_clean is True
    assert len(summary.staged_files) == 0
    assert len(summary.unstaged_files) == 0


def test_working_tree_dirty_detection(mock_git_repo):
    dirty_file = mock_git_repo / "new_file.py"
    dirty_file.write_text("x = 10\n", encoding="utf-8")

    ops = GitOperations(str(mock_git_repo))
    summary = ops.get_working_tree_summary()
    assert summary.is_clean is False
    assert "new_file.py" in summary.untracked_files


def test_file_commits_history(mock_git_repo):
    ops = GitOperations(str(mock_git_repo))
    commits = ops.get_file_commits("module_a.py", limit=10)
    assert len(commits) == 1
    assert commits[0].author == "Test Engineer"
    assert "initial core module_a" in commits[0].message


def test_churn_hotspots(mock_git_repo):
    ops = GitOperations(str(mock_git_repo))
    hotspots = ops.get_churn_hotspots(top_k=5)
    assert len(hotspots) >= 1
    file_names = [h.file_path for h in hotspots]
    assert "module_a.py" in file_names or "module_b.py" in file_names
