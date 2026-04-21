from agno.scheduler import Schedule
from app.workflows.generate_report_workflow import GenerateReportWorkflow


def build_weekly_schedule(team):
    return Schedule(
        name="weekly-executive-report",
        cron="0 9 * * 1",  # segunda-feira 09:00
        workflow=GenerateReportWorkflow(team=team),
        payload={
            "project_id": "PROJECT_ID_PLACEHOLDER",
            "project_name": "Projeto Principal",
            "report_type": "executive",
        },
    )
