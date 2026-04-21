import io
from docx import Document


def render_docx_report(context: dict) -> bytes:
    """
    Renderiza o relatório em DOCX e retorna os bytes.

    Args:
        context: dict produzido por build_report_context()

    Returns:
        bytes do arquivo .docx
    """
    doc = Document()

    doc.add_heading(context["project_name"], level=0)

    meta = doc.add_paragraph()
    meta_text = (
        f'{("Ciclo: " + context["cycle_name"] + " · ") if context["cycle_name"] else ""}'
        f'Gerado em {context["generated_at"]}'
    )
    meta.add_run(meta_text).italic = True

    doc.add_heading("Resumo executivo", level=1)
    doc.add_paragraph(context["narrative"])

    doc.add_heading("Métricas", level=1)
    m = context["metrics"]
    for label, val in [
        ("Issues totais", m["total"]),
        ("Em atraso", m["overdue"]),
        ("Bloqueadas", m["blocked"]),
        ("Prioridade alta", m["high_priority"]),
    ]:
        p = doc.add_paragraph(style="List Bullet")
        p.add_run(f"{label}: ").bold = True
        p.add_run(str(val))

    doc.add_heading("Carga por responsável", level=1)
    if m["top_workload"]:
        table = doc.add_table(rows=1, cols=2)
        table.style = "Light Grid Accent 1"
        hdr = table.rows[0].cells
        hdr[0].text = "Responsável"
        hdr[1].text = "Issues"
        for name, count in m["top_workload"]:
            row = table.add_row().cells
            row[0].text = name
            row[1].text = str(count)

    doc.add_heading("Issues em destaque", level=1)
    if context["issues"]:
        table = doc.add_table(rows=1, cols=4)
        table.style = "Light Grid Accent 1"
        hdr = table.rows[0].cells
        for i, h in enumerate(["ID", "Título", "Status", "Responsável"]):
            hdr[i].text = h
        for issue in context["issues"][:20]:
            row = table.add_row().cells
            row[0].text = issue.get("identifier", "")
            row[1].text = issue.get("title", "")
            row[2].text = (issue.get("state") or {}).get("name", "—")
            row[3].text = (issue.get("assignee") or {}).get("name", "—")

    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()
