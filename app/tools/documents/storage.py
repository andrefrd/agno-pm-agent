from datetime import datetime
from app.db.supabase import get_supabase
from app.core.settings import settings


def store_artifact(
    file_bytes: bytes,
    file_name: str,
    content_type: str,
    request_id: str,
    artifact_type: str,
) -> dict:
    """
    Faz upload no Supabase Storage e registra na tabela artifacts.

    Args:
        file_bytes: conteúdo binário do arquivo
        file_name: nome final do arquivo
        content_type: mime type (application/pdf, application/vnd.openxmlformats-officedocument.wordprocessingml.document)
        request_id: UUID do report_request associado
        artifact_type: 'docx' ou 'pdf'

    Returns:
        {id, file_url, file_name}
    """
    sb = get_supabase()
    ts = datetime.utcnow().strftime("%Y%m%d-%H%M%S")
    path = f"{request_id}/{ts}-{file_name}"

    sb.storage.from_(settings.supabase_storage_bucket).upload(
        path=path,
        file=file_bytes,
        file_options={"content-type": content_type},
    )

    signed = sb.storage.from_(settings.supabase_storage_bucket).create_signed_url(
        path=path, expires_in=60 * 60 * 24 * 7  # 7 dias
    )
    url = signed["signedURL"]

    row = (
        sb.table("artifacts")
        .insert(
            {
                "request_id": request_id,
                "artifact_type": artifact_type,
                "file_url": url,
                "file_name": file_name,
            }
        )
        .execute()
    )

    return {"id": row.data[0]["id"], "file_url": url, "file_name": file_name}


def get_artifact_link(artifact_id: str) -> str:
    """Retorna a URL assinada de um artefato pelo ID."""
    sb = get_supabase()
    r = sb.table("artifacts").select("file_url").eq("id", artifact_id).single().execute()
    return r.data["file_url"]
