"""AST Static Analysis engine for symbol discovery, caller tracing, and blast radius calculation."""
from __future__ import annotations

import ast
from pathlib import Path
from typing import Dict, List, Optional, Set, Tuple

from gitarchaeologist.core.git_ops import GitOperations
from gitarchaeologist.core.models import (
    BlastRadiusReport,
    CallerReference,
    SemanticBlameReport,
    SymbolLocation,
)


class CodeSymbolVisitor(ast.NodeVisitor):
    """Extracts top-level and class-level functions and classes with exact line spans."""

    def __init__(self, file_path: str):
        self.file_path = file_path
        self.symbols: List[SymbolLocation] = []
        self._current_class: Optional[str] = None

    def visit_ClassDef(self, node: ast.ClassDef):
        name = node.name
        self.symbols.append(
            SymbolLocation(
                name=name,
                kind="class",
                file_path=self.file_path,
                start_line=node.lineno,
                end_line=node.end_lineno or node.lineno,
                docstring=ast.get_docstring(node),
            )
        )
        old_class = self._current_class
        self._current_class = name
        self.generic_visit(node)
        self._current_class = old_class

    def visit_FunctionDef(self, node: ast.FunctionDef):
        params = [arg.arg for arg in node.args.args]
        symbol_name = f"{self._current_class}.{node.name}" if self._current_class else node.name
        self.symbols.append(
            SymbolLocation(
                name=symbol_name,
                kind="function",
                file_path=self.file_path,
                start_line=node.lineno,
                end_line=node.end_lineno or node.lineno,
                parameters=params,
                docstring=ast.get_docstring(node),
            )
        )
        self.generic_visit(node)

    def visit_AsyncFunctionDef(self, node: ast.AsyncFunctionDef):
        params = [arg.arg for arg in node.args.args]
        symbol_name = f"{self._current_class}.{node.name}" if self._current_class else node.name
        self.symbols.append(
            SymbolLocation(
                name=symbol_name,
                kind="async_function",
                file_path=self.file_path,
                start_line=node.lineno,
                end_line=node.end_lineno or node.lineno,
                parameters=params,
                docstring=ast.get_docstring(node),
            )
        )
        self.generic_visit(node)


class CallSiteVisitor(ast.NodeVisitor):
    """Finds all invocations of a specific symbol or method name."""

    def __init__(self, target_name: str, file_path: str, source_lines: List[str]):
        self.target_name = target_name.split(".")[-1]  # Match method or function name
        self.file_path = file_path
        self.source_lines = source_lines
        self.matches: List[CallerReference] = []
        self._enclosing_symbol: Optional[str] = None

    def visit_FunctionDef(self, node: ast.FunctionDef):
        old = self._enclosing_symbol
        self._enclosing_symbol = node.name
        self.generic_visit(node)
        self._enclosing_symbol = old

    def visit_AsyncFunctionDef(self, node: ast.AsyncFunctionDef):
        old = self._enclosing_symbol
        self._enclosing_symbol = node.name
        self.generic_visit(node)
        self._enclosing_symbol = old

    def visit_Call(self, node: ast.Call):
        called_name = ""
        if isinstance(node.func, ast.Name):
            called_name = node.func.id
        elif isinstance(node.func, ast.Attribute):
            called_name = node.func.attr

        if called_name == self.target_name:
            line_no = node.lineno
            line_code = self.source_lines[line_no - 1].strip() if 0 <= line_no - 1 < len(self.source_lines) else ""
            self.matches.append(
                CallerReference(
                    symbol_name=self.target_name,
                    caller_file=self.file_path,
                    caller_symbol=self._enclosing_symbol,
                    line_number=line_no,
                    line_code=line_code,
                )
            )
        self.generic_visit(node)


class AstAnalyzer:
    """Performs AST-driven structural and relational analysis across the repository."""

    def __init__(self, repo_root: Optional[str] = None):
        self.repo_root = Path(repo_root).resolve() if repo_root else Path.cwd().resolve()

    def get_python_files(self) -> List[Path]:
        """Collect all non-ignored Python source files."""
        files = []
        ignored_parts = {".git", ".venv", "venv", "__pycache__", "build", "dist", ".tox"}
        for p in self.repo_root.rglob("*.py"):
            if not any(part in ignored_parts for part in p.parts):
                files.append(p)
        return files

    def extract_symbols(self, file_path: str) -> List[SymbolLocation]:
        """Extract all functions and classes from a Python file."""
        abs_path = (self.repo_root / file_path).resolve()
        if not abs_path.exists():
            return []

        try:
            code = abs_path.read_text(encoding="utf-8", errors="replace")
            tree = ast.parse(code, filename=str(abs_path))
            rel_path = str(abs_path.relative_to(self.repo_root))
            visitor = CodeSymbolVisitor(rel_path)
            visitor.visit(tree)
            return visitor.symbols
        except Exception:
            return []

    def find_callers(self, symbol_name: str, exclude_file: Optional[str] = None) -> List[CallerReference]:
        """Search all Python files in the repository for invocations of symbol_name."""
        callers: List[CallerReference] = []
        py_files = self.get_python_files()

        for f in py_files:
            rel_path = str(f.relative_to(self.repo_root))
            if exclude_file and rel_path == exclude_file:
                continue
            try:
                content = f.read_text(encoding="utf-8", errors="replace")
                if symbol_name.split(".")[-1] not in content:
                    continue  # Fast string pre-filter before AST parse

                tree = ast.parse(content, filename=str(f))
                lines = content.splitlines()
                visitor = CallSiteVisitor(symbol_name, rel_path, lines)
                visitor.visit(tree)
                callers.extend(visitor.matches)
            except Exception:
                continue

        return callers

    def calculate_blast_radius(self, target: str) -> BlastRadiusReport:
        """Compute the architectural blast radius of modifying a file or a symbol."""
        symbols_to_check: List[str] = []
        target_path = (self.repo_root / target).resolve()

        if target_path.exists() and target_path.is_file():
            # Target is a file: extract all its symbols
            symbols = self.extract_symbols(target)
            symbols_to_check = [s.name for s in symbols]
            file_target = target
        else:
            # Target is a specific symbol name
            symbols_to_check = [target]
            file_target = ""

        all_direct_callers: List[CallerReference] = []
        impacted_files_set: Set[str] = set()

        for sym in symbols_to_check:
            callers = self.find_callers(sym, exclude_file=file_target if file_target else None)
            all_direct_callers.extend(callers)
            for c in callers:
                impacted_files_set.add(c.caller_file)

        call_count = len(all_direct_callers)
        file_count = len(impacted_files_set)

        # Quantitative risk scoring (0.0 to 10.0)
        risk_score = min(10.0, (call_count * 0.8) + (file_count * 1.5))
        if risk_score >= 7.5 or file_count >= 5:
            risk_level = "CRITICAL"
        elif risk_score >= 4.5 or file_count >= 3:
            risk_level = "HIGH"
        elif risk_score >= 2.0:
            risk_level = "MEDIUM"
        else:
            risk_level = "LOW"

        recommendations = []
        if risk_level in ("HIGH", "CRITICAL"):
            recommendations.append(
                f"Modifying '{target}' breaks or alters behavior in {file_count} downstream files."
            )
            recommendations.append(
                "Maintain backward-compatible function signatures or provide deprecation wrappers."
            )
            recommendations.append(
                f"Execute regression test suites for: {', '.join(list(impacted_files_set)[:4])}."
            )
        elif risk_level == "MEDIUM":
            recommendations.append("Verify callers in directly connected files before merging changes.")
        else:
            recommendations.append("Low external coupling detected. Safe for localized refactoring.")

        return BlastRadiusReport(
            changed_target=target,
            target_symbols=symbols_to_check,
            direct_callers=all_direct_callers,
            impacted_files=sorted(list(impacted_files_set)),
            risk_level=risk_level,
            risk_score=round(risk_score, 1),
            recommendations=recommendations,
        )

    def semantic_blame(self, file_path: str, symbol_name: str, git_ops: GitOperations) -> Optional[SemanticBlameReport]:
        """Perform AST-bounded blame to find author lineage for a specific function or class."""
        symbols = self.extract_symbols(file_path)
        matching_symbol = next((s for s in symbols if s.name == symbol_name or s.name.endswith(f".{symbol_name}")), None)

        if not matching_symbol:
            return None

        blame_entries = git_ops.get_blame_lines(
            file_path=file_path,
            start_line=matching_symbol.start_line,
            end_line=matching_symbol.end_line,
        )

        if not blame_entries:
            # Fallback to file commits
            file_commits = git_ops.get_file_commits(file_path, limit=5)
            first_c = file_commits[-1] if file_commits else None
            last_c = file_commits[0] if file_commits else None
            return SemanticBlameReport(
                file_path=file_path,
                symbol_name=symbol_name,
                symbol_kind=matching_symbol.kind,
                start_line=matching_symbol.start_line,
                end_line=matching_symbol.end_line,
                primary_author=last_c.author if last_c else "Unknown",
                original_commit_sha=first_c.sha if first_c else "initial",
                original_commit_date=first_c.date if first_c else "unknown",
                original_commit_message=first_c.message if first_c else "Initial commit",
                last_commit_sha=last_c.sha if last_c else "head",
                last_commit_date=last_c.date if last_c else "unknown",
                last_commit_message=last_c.message if last_c else "Working copy edit",
                commit_count=len(file_commits),
                contributing_authors=list({c.author for c in file_commits}),
            )

        # Aggregate author contributions
        authors_freq: Dict[str, int] = {}
        shas_seen: Set[str] = set()
        dates: List[str] = []

        for entry in blame_entries:
            auth = entry["author"]
            authors_freq[auth] = authors_freq.get(auth, 0) + 1
            shas_seen.add(entry["sha"])
            if entry["date"] and entry["date"] != "unknown":
                dates.append(entry["date"])

        sorted_authors = sorted(authors_freq.items(), key=lambda x: x[1], reverse=True)
        primary_author = sorted_authors[0][0] if sorted_authors else "Unknown"
        dates.sort()

        # Get file commit log for descriptions
        commits = git_ops.get_file_commits(file_path, limit=10)
        orig_commit = commits[-1] if commits else None
        last_commit = commits[0] if commits else None

        return SemanticBlameReport(
            file_path=file_path,
            symbol_name=symbol_name,
            symbol_kind=matching_symbol.kind,
            start_line=matching_symbol.start_line,
            end_line=matching_symbol.end_line,
            primary_author=primary_author,
            original_commit_sha=orig_commit.sha if orig_commit else list(shas_seen)[-1],
            original_commit_date=dates[0] if dates else "unknown",
            original_commit_message=orig_commit.message if orig_commit else "Initial symbol creation",
            last_commit_sha=last_commit.sha if last_commit else list(shas_seen)[0],
            last_commit_date=dates[-1] if dates else "unknown",
            last_commit_message=last_commit.message if last_commit else "Latest modification",
            commit_count=len(shas_seen),
            contributing_authors=[a[0] for a in sorted_authors],
        )
