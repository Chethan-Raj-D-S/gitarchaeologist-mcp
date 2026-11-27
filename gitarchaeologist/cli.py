"""Command-line interface for GitArchaeologist."""
from __future__ import annotations

import argparse
import sys
from gitarchaeologist.core.ast_analyzer import AstAnalyzer
from gitarchaeologist.core.git_ops import GitOperations
from gitarchaeologist.mcp.server import main as run_mcp_server


def main():
    parser = argparse.ArgumentParser(
        prog="gitarchaeologist",
        description="100% Offline Git Graph & AST Blast-Radius Intelligence MCP Server",
    )
    subparsers = parser.add_subparsers(dest="command", help="Available subcommands")

    # Serve command (MCP stdio)
    subparsers.add_parser("serve", help="Launch the JSON-RPC 2.0 stdio MCP server")

    # Status command
    subparsers.add_parser("status", help="Inspect working tree status and diff summary")

    # Blast radius command
    br_parser = subparsers.add_parser("blast-radius", help="Calculate blast radius of a file or symbol")
    br_parser.add_argument("target", help="Relative file path or symbol name")

    # Blame command
    blame_parser = subparsers.add_parser("blame", help="Perform AST semantic blame on a symbol")
    blame_parser.add_argument("file_path", help="Relative file path")
    blame_parser.add_argument("symbol_name", help="Name of function or class")

    # Hotspots command
    subparsers.add_parser("hotspots", help="Show file churn hotspots")

    args = parser.parse_args()

    if args.command == "serve" or args.command is None:
        run_mcp_server()
        return

    git_ops = GitOperations()
    analyzer = AstAnalyzer(git_ops._root)

    if args.command == "status":
        summary = git_ops.get_working_tree_summary()
        print(summary.summary_text)

    elif args.command == "blast-radius":
        report = analyzer.calculate_blast_radius(args.target)
        print(f"\n[BLAST RADIUS REPORT: {report.changed_target}]")
        print(f"Risk Level: {report.risk_level} (Score: {report.risk_score}/10.0)")
        print(f"Impacted Downstream Files ({len(report.impacted_files)}): {', '.join(report.impacted_files) if report.impacted_files else 'None'}")
        print(f"Direct Callers Count: {len(report.direct_callers)}")
        for c in report.direct_callers:
            print(f"  ├─ {c.caller_file}:{c.line_number} in {c.caller_symbol or 'module'} -> `{c.line_code}`")
        if report.recommendations:
            print("\nRecommendations:")
            for r in report.recommendations:
                print(f"  • {r}")

    elif args.command == "blame":
        report = analyzer.semantic_blame(args.file_path, args.symbol_name, git_ops)
        if not report:
            print(f"Error: Symbol '{args.symbol_name}' not found in '{args.file_path}'.")
            sys.exit(1)
        print(f"\n[SEMANTIC BLAME: {report.file_path}:{report.symbol_name}]")
        print(f"Kind: {report.symbol_kind} (Lines: {report.start_line}-{report.end_line})")
        print(f"Primary Author: {report.primary_author}")
        print(f"Original Commit: {report.original_commit_sha} on {report.original_commit_date} - {report.original_commit_message}")
        print(f"Latest Commit: {report.last_commit_sha} on {report.last_commit_date} - {report.last_commit_message}")
        print(f"Total Authors: {', '.join(report.contributing_authors)}")

    elif args.command == "hotspots":
        hotspots = git_ops.get_churn_hotspots()
        print("\n[TOP CHURN HOTSPOTS]")
        for h in hotspots:
            print(f"#{h.churn_rank} {h.file_path} | Commits: {h.commit_count} (+{h.insertions}/-{h.deletions}) | {h.risk_assessment}")


if __name__ == "__main__":
    main()
