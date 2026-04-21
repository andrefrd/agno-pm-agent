from agno.os.interfaces.whatsapp import Whatsapp
from app.core.settings import settings


def build_whatsapp_interface(team):
    return Whatsapp(
        team=team,
        access_token=settings.whatsapp_access_token,
        phone_number_id=settings.whatsapp_phone_number_id,
        verify_token=settings.whatsapp_verify_token,
    )
