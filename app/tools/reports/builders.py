from datetime import datetime, timezone


def compute_metrics(issues: list[dict]) -> dict:
    """
    Calcula métricas agregadas a partir de uma lista de issues do Linear.

    Args:
        issues: lista de dicts retornados pelo Linear MCP

    Returns:
        dict com total, by_state, overdue, blocked, high_priority, top_workload
    """
    now = datetime.now(timezone.utc)
    total = len(issues)
    by_state: dict[str, int] = {}
    overdue = blocked = high_priority = 0
    workload: dict[str, int] = {}

    for issue in issues:
        state_name = (issue.get("state") or {}).get("name", "Unknown")
        by_state[state_name] = by_state.get(state_name, 0) + 1

        due = issue.get("dueDate")
        if (
            due
            and datetime.fromisoformat(due.replace("Z", "+00:00")) < now
            and state_name not in ("Done", "Canceled", "Completed")
        ):
            overdue += 1

        labels = (issue.get("labels") or {}).get("nodes", []) or issue.get("labels", [])
        if any("block" in (l.get("name", "").lower()) for l in labels):
            blocked += 1

        if issue.get("priority") in (1, 2):
            high_priority += 1

        assignee = (issue.get("assignee") or {}).get("name")
        if assignee:
            workload[assignee] = workload.get(assignee, 0) + 1

    return {
        "total": total,
        "by_state": by_state,
        "overdue": overdue,
        "blocked": blocked,
        "high_priority": high_priority,
        "top_workload": sorted(workload.items(), key=lambda x: -x[1])[:5],
    }


def build_report_context(
    project_name: str,
    cycle_name: str | None,
    issues: list[dict],
    narrative: str,
) -> dict:
    """
    Monta o contexto Jinja2 usado pelo renderer de documentos.

    Args:
        project_name: nome do projeto
        cycle_name: nome do ciclo/sprint (opcional)
        issues: lista de issues já coletada
        narrative: texto narrativo produzido pelo Reporting Agent

    Returns:
        dict com todos os campos usados por docx/pdf renderers
    """
    return {
        "project_name": project_name,
        "cycle_name": cycle_name,
        "generated_at": datetime.now(timezone.utc).strftime("%d/%m/%Y %H:%M UTC"),
        "metrics": compute_metrics(issues),
        "issues": issues,
        "narrative": narrative,
    }
