"""Unit tests for AST Blast Radius calculations."""
from gitarchaeologist.core.ast_analyzer import AstAnalyzer


def test_blast_radius_for_symbol(mock_git_repo):
    analyzer = AstAnalyzer(str(mock_git_repo))
    report = analyzer.calculate_blast_radius("compute_hash")

    assert report.changed_target == "compute_hash"
    assert len(report.direct_callers) == 2
    assert "module_b.py" in report.impacted_files
    assert "module_c.py" in report.impacted_files
    assert report.risk_level in ("MEDIUM", "HIGH")
    assert len(report.recommendations) > 0


def test_blast_radius_for_file(mock_git_repo):
    analyzer = AstAnalyzer(str(mock_git_repo))
    report = analyzer.calculate_blast_radius("module_a.py")

    assert report.changed_target == "module_a.py"
    # module_a.py defines compute_hash and TokenManager (both called in module_b/c)
    assert len(report.direct_callers) >= 2
    assert "module_b.py" in report.impacted_files
    assert len(report.impacted_files) >= 2


def test_blast_radius_isolated_symbol(mock_git_repo):
    analyzer = AstAnalyzer(str(mock_git_repo))
    # audit_log in module_c.py is not called by any other module
    report = analyzer.calculate_blast_radius("audit_log")

    assert report.changed_target == "audit_log"
    assert len(report.direct_callers) == 0
    assert len(report.impacted_files) == 0
    assert report.risk_level == "LOW"
    assert report.risk_score == 0.0
