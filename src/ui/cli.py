import typer

from src.services.ai_service import AIService
from src.services.study_service import StudyService
from src.storage import TinyDBDeckRepository
from src.ui.menus import QuickdrawMenus

app = typer.Typer(add_completion=False, no_args_is_help=False)


@app.callback(invoke_without_command=True)
def main() -> None:
    repository = TinyDBDeckRepository()
    try:
        QuickdrawMenus(
            repository=repository,
            study_service=StudyService(repository),
            ai_service=AIService(),
        ).run()
    finally:
        repository.close()
