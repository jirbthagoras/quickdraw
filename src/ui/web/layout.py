from nicegui import ui

from src.services.ai_service import AIService
from src.services.application_service import QuickdrawActions
from src.ui.web import ai, cards, decks, import_export, study
from src.ui.web.context import WebContext
from src.ui.web.theme import apply_theme


def build_page(actions: QuickdrawActions, ai_service: AIService) -> WebContext:
    apply_theme()
    ctx = WebContext(actions, ai_service)
    body = ui.query("body")

    _build_header()

    with ui.column().classes("w-full min-h-screen gap-0"):
        with ui.column().classes("qd-shell w-full gap-3 pt-4"):
            ui.label(
                "Kartu belajar yang tersimpan di perangkat ini."
            ).classes("text-sm qd-muted")

            with ui.tabs().classes("w-full") as tabs:
                deck_tab = ui.tab("Dek", icon="style")
                card_tab = ui.tab("Kartu", icon="view_list")
                study_tab = ui.tab("Belajar", icon="school")
                import_tab = ui.tab("Impor", icon="upload_file")
                ai_tab = ui.tab("Buat dengan AI", icon="auto_awesome")

            ctx.tabs = tabs
            ctx.tabs_by_key = {
                "decks": deck_tab,
                "cards": card_tab,
                "study": study_tab,
                "import": import_tab,
                "ai": ai_tab,
            }

            def update_study_mode(event) -> None:
                if event.value == "Belajar":
                    body.classes(add="qd-study")
                else:
                    body.classes(remove="qd-study")

            tabs.on_value_change(update_study_mode)

            with ui.tab_panels(tabs, value=deck_tab).classes("w-full"):
                with ui.tab_panel(deck_tab):
                    decks.build_panel(ctx)
                with ui.tab_panel(card_tab):
                    cards.build_panel(ctx)
                with ui.tab_panel(study_tab):
                    study.build_panel(ctx)
                with ui.tab_panel(import_tab):
                    import_export.build_panel(ctx)
                with ui.tab_panel(ai_tab):
                    ai.build_panel(ctx)

    return ctx


def _build_header() -> None:
    with ui.header().classes("items-center justify-between px-4 py-2").style(
        "background: linear-gradient(90deg, #4f46e5, #7c3aed)"
    ):
        with ui.row().classes("items-center gap-2"):
            ui.icon("style", size="md")
            ui.label("Quickdraw").classes("text-xl font-bold")
            ui.label("Belajar • Ulangi • Kuasai").classes(
                "text-xs qd-muted qd-hide-sm"
            )
        dark = ui.dark_mode()
        ui.button(icon="brightness_4", on_click=dark.toggle).props(
            'flat round color=white aria-label="Mode gelap"'
        ).tooltip("Mode gelap")
