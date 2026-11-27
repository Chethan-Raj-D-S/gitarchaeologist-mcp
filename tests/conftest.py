"""Pytest fixtures for isolated local Git and AST testing."""
import subprocess
import tempfile
from pathlib import Path
import pytest


@pytest.fixture
def mock_git_repo(tmp_path: Path):
    """Creates a temporary, self-contained Git repository with realistic Python code."""
    repo_dir = tmp_path / "test_repo"
    repo_dir.mkdir()

    def run_cmd(args):
        subprocess.run(
            ["git"] + args,
            cwd=str(repo_dir),
            check=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )

    run_cmd(["init", "--initial-branch=main"])
    run_cmd(["config", "user.name", "Test Engineer"])
    run_cmd(["config", "user.email", "test@example.com"])

    # Create module_a.py (provider)
    file_a = repo_dir / "module_a.py"
    file_a.write_text(
        '"""Core library module."""\n\n'
        "def compute_hash(data: str) -> str:\n"
        '    """Returns simple hash of data."""\n'
        "    return f'hash_{len(data)}'\n\n"
        "class TokenManager:\n"
        "    def generate_token(self, user_id: str) -> str:\n"
        "        return f'token_{user_id}'\n",
        encoding="utf-8",
    )

    run_cmd(["add", "module_a.py"])
    run_cmd(["commit", "-m", "feat: initial core module_a"])

    # Create module_b.py (consumer 1)
    file_b = repo_dir / "module_b.py"
    file_b.write_text(
        "from module_a import compute_hash, TokenManager\n\n"
        "def process_payload(payload: str):\n"
        "    h = compute_hash(payload)\n"
        "    mgr = TokenManager()\n"
        "    tok = mgr.generate_token('usr_1')\n"
        "    return h, tok\n",
        encoding="utf-8",
    )

    # Create module_c.py (consumer 2)
    file_c = repo_dir / "module_c.py"
    file_c.write_text(
        "from module_a import compute_hash\n\n"
        "def audit_log(event: str):\n"
        "    val = compute_hash(event)\n"
        "    print(val)\n",
        encoding="utf-8",
    )

    run_cmd(["add", "module_b.py", "module_c.py"])
    run_cmd(["commit", "-m", "feat: add consumers module_b and module_c"])

    return repo_dir
