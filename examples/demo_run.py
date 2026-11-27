"""Interactive demonstration of GitArchaeologist offline intelligence."""
import json
import sys
from pathlib import Path

# Add project root to sys.path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from gitarchaeologist.core.ast_analyzer import AstAnalyzer
from gitarchaeologist.core.git_ops import GitOperations


def main():
    print("=" * 80)
    print("🔍 GitArchaeologist-MCP: Offline Git & AST Intelligence Live Demo")
    print("=" * 80)

    git_ops = GitOperations()
    analyzer = AstAnalyzer(git_ops._root)

    print(f"\n📁 Target Repository Root: {git_ops._root}")
    print(f"🌿 Current Branch: {git_ops.get_current_branch()}")

    print("\n" + "-" * 40)
    print("1. WORKING TREE SUMMARY")
    print("-" * 40)
    summary = git_ops.get_working_tree_summary()
    print(summary.summary_text)

    print("\n" + "-" * 40)
    print("2. CHURN HOTSPOTS (TOP 5)")
    print("-" * 40)
    hotspots = git_ops.get_churn_hotspots(top_k=5)
    for h in hotspots:
        print(f"#{h.churn_rank} {h.file_path} | Commits: {h.commit_count} (+{h.insertions}/-{h.deletions}) | {h.risk_assessment}")

    print("\n" + "-" * 40)
    print("3. AST BLAST RADIUS ANALYSIS")
    print("-" * 40)
    # Check blast radius for GitOperations
    report = analyzer.calculate_blast_radius("GitOperations")
    print(f"Target Symbol: {report.changed_target}")
    print(f"Risk Level: {report.risk_level} (Score: {report.risk_score}/10.0)")
    print(f"Impacted Files: {', '.join(report.impacted_files) if report.impacted_files else 'None'}")
    print(f"Direct Callers Count: {len(report.direct_callers)}")
    for c in report.direct_callers[:5]:
        print(f"  ├─ {c.caller_file}:{c.line_number} in {c.caller_symbol or 'module'} -> `{c.line_code}`")

    print("\n✅ Demo completed successfully.")


if __name__ == "__main__":
    main()
