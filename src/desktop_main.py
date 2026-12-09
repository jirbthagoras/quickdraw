from src.services.ai_service import AIService
from src.services.application_service import QuickdrawActions
from src.services.study_service import StudyService
from src.storage import TinyDBDeckRepository
from src.ui.desktop import run


def main() -> None:
    repository = TinyDBDeckRepository()
    try:
        actions = QuickdrawActions(
            repository,
            StudyService(repository),
            AIService(),
        )
        run(actions)
    finally:
        repository.close()


if __name__ == "__main__":
    main()
