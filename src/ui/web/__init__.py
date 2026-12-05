from src.services.ai_service import AIService
from src.services.application_service import QuickdrawActions
from src.ui.web.layout import build_page


def build_ui(actions: QuickdrawActions, ai_service: AIService) -> None:
    build_page(actions, ai_service)


__all__ = ["build_ui"]
