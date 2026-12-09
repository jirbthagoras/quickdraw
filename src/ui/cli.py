import typer

from src import __version__
from src.services.ai_service import AIService
from src.services.study_service import StudyService
from src.storage import TinyDBDeckRepository
from src.ui.menus import QuickdrawMenus

app = typer.Typer(
    add_completion=False,
    no_args_is_help=False,
    subcommand_metavar="",
    help="Quickdraw — kartu belajar yang tersimpan di terminal.",
)


@app.callback(invoke_without_command=True)
def main(
    version: bool = typer.Option(
        False,
        "--version",
        help="Tampilkan versi Quickdraw.",
        is_eager=True,
    ),
) -> None:
    """Jalankan antarmuka interaktif Quickdraw di terminal."""
    if version:
        typer.echo(f"Quickdraw {__version__}")
        raise typer.Exit()
    repository = TinyDBDeckRepository()
    try:
        QuickdrawMenus(
            repository=repository,
            study_service=StudyService(repository),
            ai_service=AIService(),
        ).run()
    finally:
        repository.close()
