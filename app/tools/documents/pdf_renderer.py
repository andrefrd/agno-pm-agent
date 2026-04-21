from pathlib import Path
from jinja2 import Environment, FileSystemLoader
from weasyprint import HTML

_TEMPLATE_DIR = Path(__file__).parent / "templates"
_env = Environment(loader=FileSystemLoader(_TEMPLATE_DIR))


def render_pdf_report(context: dict) -> bytes:
    """
    Renderiza o relatório em PDF via template HTML + WeasyPrint.

    Args:
        context: dict produzido por build_report_context()

    Returns:
        bytes do arquivo .pdf
    """
    html_str = _env.get_template("report.html").render(**context)
    return HTML(string=html_str).write_pdf()
