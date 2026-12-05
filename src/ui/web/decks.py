from nicegui import ui

from src.models import Deck
from src.services.study_service import DeckStats
from src.ui.web.common import ask_confirmation, empty_state, notify_error, render_metric
from src.ui.web.context import WebContext


def build_panel(ctx: WebContext) -> None:
    actions = ctx.actions

    with ui.column().classes("w-full gap-1"):
        ui.label("Dek belajar").classes("text-2xl font-semibold")
        ui.label("Ringkasan kemajuan dan statistik semua dek.").classes(
            "text-sm qd-muted"
        )

    with ui.card().classes("w-full qd-card").props("flat bordered"):
        with ui.row().classes("w-full items-end gap-2"):
            name_input = (
                ui.input("Nama dek", placeholder="Contoh: Biologi kelas 11")
                .props("outlined dense")
                .classes("flex-grow")
            )
            ui.button("Buat dek", icon="add", on_click=lambda: create_deck()).props(
                "unelevated"
            )

    def create_deck() -> None:
        try:
            deck = actions.create_deck(name_input.value or "")
        except ValueError as error:
            notify_error(error)
            return
        name_input.value = ""
        ui.notify(f'Dek "{deck.name}" berhasil dibuat.', type="positive")
        ctx.sync_selectors()
        ctx.refresh("decks")

    def delete_deck(deck_id: str) -> None:
        if not actions.delete_deck(deck_id):
            ui.notify("Dek tidak ditemukan.", type="negative")
            return
        if ctx.state.card_deck_id == deck_id:
            ctx.state.card_deck_id = None
            ctx.state.card_page = 0
        if ctx.state.study_deck_id == deck_id:
            ctx.state.study_deck_id = None
            ctx.state.study.reset()
        ui.notify("Dek berhasil dihapus.", type="positive")
        ctx.sync_selectors()
        ctx.refresh("decks", "cards", "study")

    def render_deck_card(deck: Deck, stats: DeckStats) -> None:
        with ui.card().classes("w-full qd-card qd-deck-card").props("flat bordered"):
            with ui.row().classes("w-full items-start justify-between gap-2"):
                with ui.column().classes("min-w-0 gap-0"):
                    ui.label(deck.name).classes("text-lg font-semibold truncate")
                    ui.label(f"{stats.total_cards} kartu dalam dek ini").classes(
                        "text-xs qd-muted"
                    )
                with ui.row().classes("gap-1"):
                    ui.button(
                        icon="visibility",
                        on_click=lambda deck_id=deck.id: ctx.open_cards(deck_id),
                    ).props(
                        'flat round dense aria-label="Lihat kartu"'
                    ).tooltip("Lihat kartu")
                    ui.button(
                        icon="delete",
                        on_click=lambda deck_id=deck.id, name=deck.name: (
                            ask_confirmation(
                                f"Hapus dek {name!r} beserta semua kartunya?",
                                lambda: delete_deck(deck_id),
                            )
                        ),
                    ).props(
                        'flat round dense color=negative aria-label="Hapus dek"'
                    ).tooltip("Hapus dek")

            with ui.element("div").classes("qd-grid-metrics w-full mt-1"):
                render_metric("Baru", stats.new_cards)
                render_metric("Jatuh tempo", stats.due_today)
                render_metric("Dikuasai", stats.mastered_cards)
                render_metric("Total lupa", stats.total_lapses)

            mastery = (
                stats.mastered_cards / stats.total_cards if stats.total_cards else 0
            )
            with ui.row().classes("w-full items-center gap-3 mt-1"):
                ui.label(f"Penguasaan · {mastery:.0%}").classes(
                    "text-xs font-medium whitespace-nowrap"
                )
                ui.linear_progress(value=mastery, show_value=False).props(
                    "rounded"
                ).classes("flex-grow")

            ui.button(
                "Mulai belajar",
                icon="school",
                on_click=lambda deck_id=deck.id: ctx.open_study(deck_id),
            ).props("unelevated").classes("w-full mt-1")

    with ui.column().classes("w-full gap-4"):
        @ui.refreshable
        def deck_grid() -> None:
            decks = actions.list_decks()
            if not decks:
                empty_state(
                    "Belum ada dek. Buat dek baru untuk mulai belajar.", "style"
                )
                return

            summaries = [(deck, actions.deck_stats(deck)) for deck in decks]
            totals = {
                "Dek": len(decks),
                "Kartu": sum(stats.total_cards for _, stats in summaries),
                "Jatuh tempo": sum(stats.due_today for _, stats in summaries),
                "Dikuasai": sum(stats.mastered_cards for _, stats in summaries),
            }
            with ui.element("div").classes("qd-grid-metrics w-full"):
                for label, value in totals.items():
                    render_metric(label, value)

            with ui.element("div").classes("qd-grid-decks w-full"):
                for deck, stats in summaries:
                    render_deck_card(deck, stats)

        deck_grid()

    ctx.refreshers["decks"] = deck_grid.refresh
