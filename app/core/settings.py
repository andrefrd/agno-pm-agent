from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # OpenAI
    openai_api_key: str

    # Linear
    linear_api_key: str | None = None
    linear_mcp_url: str = "https://mcp.linear.app/mcp"

    # Supabase
    supabase_url: str
    supabase_service_key: str
    supabase_storage_bucket: str = "artifacts"

    # WhatsApp
    whatsapp_access_token: str = ""
    whatsapp_phone_number_id: str = ""
    whatsapp_verify_token: str = ""

    # AgentOS
    agentos_db_url: str = ""
    app_public_url: str = ""

    # Modelos
    model_orchestrator: str = "gpt-5.4"
    model_worker: str = "gpt-5.4-mini"
    model_router: str = "gpt-5.4-nano"


settings = Settings()
