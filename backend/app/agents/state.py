from typing import Any, TypedDict


class DocumentInput(TypedDict, total=False):
    id: int | str
    label: str
    text: str
    language_hint: str | None
    stored_path: str | None


class CodeInput(TypedDict, total=False):
    id: int | str
    label: str
    source: str
    language: str | None


class FollowUp(TypedDict):
    stage: str  # document | code
    file_id: str
    mode: str  # retry | deep
    reason: str


class AnalysisState(TypedDict, total=False):
    submission_id: int
    analysis_type: str
    documents: list[DocumentInput]
    code_files: list[CodeInput]

    plan: str
    pending_stages: list[str]
    completed_stages: list[str]
    next: str
    steps: int

    document_results: dict[str, dict[str, Any]]
    code_results: dict[str, dict[str, Any]]
    ai_results: dict[str, dict[str, Any]]

    validation: dict[str, Any]
    followups: list[FollowUp]
    followup_history: list[FollowUp]
    followup_rounds: int
    integrity_done: bool

    report_data: dict[str, Any]
    report: dict[str, Any] | None
    status: str  # running | completed | failed
    errors: list[str]
