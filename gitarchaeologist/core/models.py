"""Data models for GitArchaeologist intelligence reports."""
from __future__ import annotations

from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


class CommitInfo(BaseModel):
    sha: str
    author: str
    email: str
    date: str
    message: str
    files_changed: List[str] = Field(default_factory=list)


class SymbolLocation(BaseModel):
    name: str
    kind: str  # function, async_function, class
    file_path: str
    start_line: int
    end_line: int
    parameters: List[str] = Field(default_factory=list)
    docstring: Optional[str] = None


class CallerReference(BaseModel):
    symbol_name: str
    caller_file: str
    caller_symbol: Optional[str] = None
    line_number: int
    line_code: str


class BlastRadiusReport(BaseModel):
    changed_target: str
    target_symbols: List[str]
    direct_callers: List[CallerReference]
    indirect_callers: List[CallerReference] = Field(default_factory=list)
    impacted_files: List[str]
    risk_level: str  # LOW, MEDIUM, HIGH, CRITICAL
    risk_score: float  # 0.0 to 10.0
    recommendations: List[str] = Field(default_factory=list)


class SemanticBlameReport(BaseModel):
    file_path: str
    symbol_name: str
    symbol_kind: str
    start_line: int
    end_line: int
    primary_author: str
    original_commit_sha: str
    original_commit_date: str
    original_commit_message: str
    last_commit_sha: str
    last_commit_date: str
    last_commit_message: str
    commit_count: int
    contributing_authors: List[str]


class ChurnHotspot(BaseModel):
    file_path: str
    commit_count: int
    insertions: int
    deletions: int
    total_churn: int
    churn_rank: int
    risk_assessment: str


class WorkingTreeSummary(BaseModel):
    branch: str
    is_clean: bool
    staged_files: List[str] = Field(default_factory=list)
    unstaged_files: List[str] = Field(default_factory=list)
    untracked_files: List[str] = Field(default_factory=list)
    diff_stats: Dict[str, Any] = Field(default_factory=dict)
    summary_text: str
