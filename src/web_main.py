from nicegui import ui

from src.services.ai_service import AIService
from src.services.application_service import QuickdrawActions
from src.services.study_service import StudyService
from src.storage import TinyDBDeckRepository
from src.ui.web import build_ui


def main() -> None:
    repository = TinyDBDeckRepository()
    ai_service = AIService()
    actions = QuickdrawActions(
        repository,
        StudyService(repository),
        ai_service,
    )
    try:
        ui.run(
            lambda: build_ui(actions, ai_service),
            host="127.0.0.1",
            port=8080,
            title="Quickdraw",
            language="id",
            reload=False,
        )
    finally:
        repository.close()


if __name__ == "__main__":
    main()
