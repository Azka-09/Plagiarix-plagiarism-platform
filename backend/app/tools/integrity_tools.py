"""Tools for the Integrity and Reporting Agent. They validate evidence and assemble report data;
they never change deterministic scores or invent matches."""

from app.agents.context import RunContext
from app.analysis.ai_indicators import analyze_ai_indicators
from app.tools.registry import Tool

BORDERLINE_SEMANTIC = 0.05
BORDERLINE_CODE = 10.0


def _ai(ctx: RunContext, text: str, language: str) -> dict:
    result = analyze_ai_indicators(text, language, ctx.perplexity_scorer).to_dict()
    result["_summary"] = f"{result['verdict']} ({result['triggered']}/{result['evaluated']} signals)"
    return result


def _validate(ctx: RunContext, state: dict) -> dict:
    issues: list[dict] = []
    requests: list[dict] = []
    done = {(r["stage"], str(r["file_id"]), r["mode"]) for r in state.get("followup_history", [])}

    def request(stage: str, file_id, mode: str, reason: str) -> None:
        issues.append({"stage": stage, "file_id": file_id, "issue": reason})
        if (stage, str(file_id), mode) not in done:
            requests.append({"stage": stage, "file_id": file_id, "mode": mode, "reason": reason})

    doc_texts = {str(d["id"]): d["text"] for d in state.get("documents", [])}
    for doc_id, text in doc_texts.items():
        result = state.get("document_results", {}).get(doc_id)
        if result is None or result.get("error"):
            request("document", doc_id, "retry", "Document analysis missing or failed.")
            continue
        analysis = result["analysis"]
        valid = [m for m in analysis["matches"] if m["query_text"] in text]
        removed = len(analysis["matches"]) - len(valid)
        if removed:
            issues.append(
                {
                    "stage": "document",
                    "file_id": doc_id,
                    "issue": f"{removed} match(es) failed text verification and were removed.",
                }
            )
            analysis["matches"] = valid
        for key in ("semantic_score", "cross_lingual_score"):
            value = analysis.get(key)
            if value is not None and not 0 <= value <= 100:
                issues.append({"stage": "document", "file_id": doc_id, "issue": f"{key} out of range."})
        threshold = analysis["threshold"]
        if not analysis["matches"] and threshold - BORDERLINE_SEMANTIC <= analysis["max_similarity"] < threshold:
            request("document", doc_id, "deep", "Borderline similarity; exhaustive corpus comparison needed.")

    for code in state.get("code_files", []):
        code_id = str(code["id"])
        result = state.get("code_results", {}).get(code_id)
        if result is None or result.get("error"):
            request("code", code_id, "retry", "Code analysis missing or failed.")
            continue
        sim = result["similarity"]
        if ctx.code_threshold - BORDERLINE_CODE <= sim["code_score"] < ctx.code_threshold and result.get(
            "prefiltered_out"
        ):
            request("code", code_id, "deep", "Borderline code similarity; compare without prefiltering.")

    complete = not any(i for i in issues if "missing" in i["issue"])
    return {
        "complete": complete and not requests,
        "issues": issues,
        "requests": requests,
        "_summary": f"{len(issues)} issue(s), {len(requests)} follow-up request(s)",
    }


def _further(ctx: RunContext, requests: list[dict], rounds: int) -> dict:
    if rounds >= ctx.max_followup_rounds:
        return {
            "followups": [],
            "_summary": f"Follow-up limit ({ctx.max_followup_rounds}) reached; finalising with available evidence",
        }
    return {"followups": requests, "_summary": f"{len(requests)} follow-up task(s) requested"}


def _status_for(analysis: dict | None, code: dict | None) -> str:
    return "complete" if (analysis or code) else "failed"


def _report(ctx: RunContext, state: dict) -> dict:
    files = []
    for doc in state.get("documents", []):
        res = state.get("document_results", {}).get(str(doc["id"]), {})
        analysis = res.get("analysis")
        files.append(
            {
                "kind": "document",
                "id": doc["id"],
                "label": doc["label"],
                "status": "failed" if res.get("error") or not analysis else "complete",
                "error": res.get("error"),
                "language": (res.get("language") or {}).get("code"),
                "language_details": res.get("language"),
                "semantic_score": analysis["semantic_score"] if analysis else None,
                "cross_lingual_score": analysis["cross_lingual_score"] if analysis else None,
                "cross_lingual": res.get("cross_lingual"),
                "max_similarity": analysis["max_similarity"] if analysis else None,
                "ai": state.get("ai_results", {}).get(str(doc["id"])),
                "analysis": analysis,
            }
        )
    for code in state.get("code_files", []):
        res = state.get("code_results", {}).get(str(code["id"]), {})
        sim = res.get("similarity")
        files.append(
            {
                "kind": "code",
                "id": code["id"],
                "label": code["label"],
                "status": "failed" if res.get("error") or not sim else "complete",
                "error": res.get("error"),
                "language": sim["language"] if sim else code.get("language"),
                "code_score": sim["code_score"] if sim else None,
                "similarity": sim,
                "ast": res.get("ast"),
            }
        )

    scores = [
        s
        for f in files
        for s in (f.get("semantic_score"), f.get("cross_lingual_score"), f.get("code_score"))
        if s is not None
    ]
    overall = round(max(scores), 2) if scores else None
    limitations = sorted({lim for f in files if f.get("analysis") for lim in f["analysis"]["limitations"]})
    if any(f.get("ai") for f in files):
        from app.analysis.ai_indicators import LIMITATIONS

        limitations.extend(LIMITATIONS)

    facts = {
        "overall_similarity": overall,
        "files": [
            {
                k: f.get(k)
                for k in ("kind", "label", "status", "language", "semantic_score", "cross_lingual_score", "code_score")
            }
            | {"ai_verdict": (f.get("ai") or {}).get("verdict")}
            for f in files
        ],
        "validation_issues": state.get("validation", {}).get("issues", []),
    }
    summary = _template_summary(facts)
    llm_summary = ctx.llm.summarise(facts) if ctx.llm else None
    report = {
        "overall_score": overall,
        "files": files,
        "summary": llm_summary or summary,
        "summary_source": "llm" if llm_summary else "template",
        "limitations": limitations,
        "validation": state.get("validation", {}),
        "followup_rounds": state.get("followup_rounds", 0),
        "engine": getattr(ctx.engine, "name", None),
        "_summary": f"report data for {len(files)} file(s); overall {overall}",
    }
    return report


def _template_summary(facts: dict) -> str:
    lines = []
    overall = facts["overall_similarity"]
    lines.append(
        "No similarity score could be computed."
        if overall is None
        else f"Highest similarity found across files: {overall:.1f}%."
    )
    for f in facts["files"]:
        if f["status"] != "complete":
            lines.append(f"{f['label']}: analysis failed.")
            continue
        if f["kind"] == "document":
            cl = "n/a" if f["cross_lingual_score"] is None else f"{f['cross_lingual_score']:.1f}%"
            lines.append(
                f"{f['label']} ({f['language']}): semantic {f['semantic_score']:.1f}%, cross-lingual {cl}, "
                f"AI-writing: {(f['ai_verdict'] or 'not evaluated').replace('_', ' ')}."
            )
        else:
            lines.append(f"{f['label']} ({f['language']}): code similarity {f['code_score']:.1f}%.")
    lines.append("Scores indicate similarity, not misconduct; a human reviewer should examine the evidence.")
    return " ".join(lines)


ai_content_analysis_tool = Tool("ai_content_analysis_tool", "AI-writing indicators", _ai)
evidence_validation_tool = Tool("evidence_validation_tool", "Validate evidence completeness", _validate)
further_investigation_tool = Tool("further_investigation_tool", "Request bounded follow-up analysis", _further)
report_generation_tool = Tool("report_generation_tool", "Assemble report data", _report)
