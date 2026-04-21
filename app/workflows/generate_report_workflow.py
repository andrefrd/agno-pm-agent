from agno.workflow import Workflow
from app.db.supabase import get_supabase


class GenerateReportWorkflow(Workflow):
    description = "Gera relatório executivo em DOCX+PDF para um projeto/ciclo."

    def __init__(self, team):
        super().__init__()
        self.team = team
        # atalho para subagentes (membros expostos pelo team)
        self.linear_ops = team.members[0]
        self.reporting = team.members[1]
        self.document = team.members[2]

    def run(
        self,
        project_id: str,
        project_name: str,
        cycle_id: str | None = None,
        report_type: str = "executive",
        user_phone: str | None = None,
    ):
        sb = get_supabase()
        req = (
            sb.table("report_requests")
            .insert(
                {
                    "report_type": report_type,
                    "target_project": project_id,
                    "target_cycle": cycle_id,
                    "user_phone": user_phone,
                    "status": "running",
                }
            )
            .execute()
        )
        request_id = req.data[0]["id"]

        # 1. coleta
        issues_msg = self.linear_ops.run(
            f"Liste todas as issues do projeto {project_id}"
            + (f" no ciclo {cycle_id}" if cycle_id else "")
            + ". Retorne JSON estruturado."
        )

        # 2. narrativa
        narrative_msg = self.reporting.run(
            f"Gere um relatório {report_type} em português para o projeto "
            f"'{project_name}'. Dados:\n{issues_msg.content}"
        )

        # 3. empacotamento
        doc_msg = self.document.run(
            f"Gere DOCX e PDF do relatório abaixo e salve com request_id='{request_id}'. "
            f"Projeto: {project_name}. Ciclo: {cycle_id or 'N/A'}.\n\n"
            f"Narrative e dados:\n{narrative_msg.content}\n\n"
            f"Issues (JSON):\n{issues_msg.content}"
        )

        sb.table("report_requests").update({"status": "done"}).eq("id", request_id).execute()
        return doc_msg.content
