"""Unit tests for AST static analysis and symbol extraction."""
from gitarchaeologist.core.ast_analyzer import AstAnalyzer
from gitarchaeologist.core.git_ops import GitOperations


def test_extract_symbols(mock_git_repo):
    analyzer = AstAnalyzer(str(mock_git_repo))
    symbols = analyzer.extract_symbols("module_a.py")
    assert len(symbols) >= 3

    names = [s.name for s in symbols]
    assert "compute_hash" in names
    assert "TokenManager" in names
    assert "TokenManager.generate_token" in names

    func = next(s for s in symbols if s.name == "compute_hash")
    assert func.kind == "function"
    assert "data" in func.parameters
    assert "Returns simple hash" in (func.docstring or "")


def test_find_callers(mock_git_repo):
    analyzer = AstAnalyzer(str(mock_git_repo))
    callers = analyzer.find_callers("compute_hash")
    # compute_hash is called in module_b.py (process_payload) and module_c.py (audit_log)
    assert len(callers) == 2
    caller_files = [c.caller_file for c in callers]
    assert "module_b.py" in caller_files
    assert "module_c.py" in caller_files

    symbols_calling = [c.caller_symbol for c in callers]
    assert "process_payload" in symbols_calling
    assert "audit_log" in symbols_calling


def test_semantic_blame(mock_git_repo):
    git_ops = GitOperations(str(mock_git_repo))
    analyzer = AstAnalyzer(str(mock_git_repo))

    report = analyzer.semantic_blame("module_a.py", "compute_hash", git_ops)
    assert report is not None
    assert report.symbol_name == "compute_hash"
    assert report.primary_author == "Test Engineer"
    assert report.start_line == 3
