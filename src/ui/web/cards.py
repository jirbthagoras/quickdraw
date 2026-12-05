from datetime import datetime, timezone

from nicegui import ui

from src.models import Card
from src.ui.web.common import ask_confirmation, deck_options, empty_state, notify_error
from src.ui.web.context import WebContext
from src.utils.helpers import parse_utc

_PAGE_SIZE = 20


def build_panel(ctx: WebContext) -> None:
    actions = ctx.actions
    options = deck_options(actions)
    if ctx.state.add_deck_id not in options:
        ctx.state.add_deck_id = next(iter(options), None)
    if ctx.state.card_deck_id not in options:
        ctx.state.card_deck_id = next(iter(options), None)

    with ui.column().classes("w-full gap-1"):
        ui.label("Kelola kartu").classes("text-2xl font-semibold")
        ui.label("Tambahkan, cari, dan rapikan kartu di setiap dek.").classes(
            "text-sm qd-muted"
        )

    with ui.card().classes("w-full qd-card").props("flat bordered"):
        ui.label("Tambahkan kartu").classes("text-base font-medium")
        add_deck_select = (
            ui.select(options, label="Dek tujuan", value=ctx.state.add_deck_id)
            .props("outlined dense")
            .classes("w-full")
        )
        ctx.selectors["add"] = add_deck_select
        add_deck_select.on_value_change(lambda e: _set_add_deck(ctx, e.value))
        front_input = (
            ui.textarea(
                "Sisi depan", placeholder="Pertanyaan atau petunjuk"
            )
            .props("outlined autogrow")
            .classes("w-full")
        )
        back_input = (
            ui.textarea(
                "Sisi belakang", placeholder="Jawaban atau penjelasan"
            )
            .props("outlined autogrow")
            .classes("w-full")
        )
        ui.button(
            "Tambahkan kartu",
            icon="add",
            on_click=lambda: add_card(),
        ).props("unelevated")

    def add_card() -> None:
        deck_id = ctx.state.add_deck_id
        if not deck_id:
            ui.notify("Pilih dek tujuan terlebih dahulu.", type="warning")
            return
        try:
            actions.add_card(
                deck_id,
                front_input.value or "",
                back_input.value or "",
            )
        except ValueError as error:
            notify_error(error)
            return
        front_input.value = ""
        back_input.value = ""
        ui.notify("Kartu berhasil ditambahkan.", type="positive")
        ctx.sync_selectors()
        ctx.refresh("decks", "cards")

    with ui.row().classes("w-full items-end gap-2 mt-2"):
        card_deck_select = (
            ui.select(options, label="Pilih dek", value=ctx.state.card_deck_id)
            .props("outlined dense")
            .classes("flex-grow")
        )
        ctx.selectors["card"] = card_deck_select
        card_deck_select.on_value_change(lambda e: _set_card_deck(ctx, e.value))

        search_input = (
            ui.input(
                "Cari kartu",
                value=ctx.state.search,
                placeholder="Cari di sisi depan atau belakang",
            )
            .props("outlined dense clearable")
            .classes("flex-grow")
        )
        search_input.on_value_change(lambda e: _set_search(ctx, e.value))

        due_switch = ui.switch("Jatuh tempo saja", value=ctx.state.due_only)
        due_switch.on_value_change(lambda e: _set_due_only(ctx, e.value))

    def show_card_details(card: Card) -> None:
        with ui.dialog() as dialog, ui.card().classes("w-full max-w-3xl qd-card"):
            ui.label("Sisi depan").classes("text-sm font-semibold qd-muted")
            ui.markdown(card.front).classes("text-lg")
            ui.separator()
            ui.label("Sisi belakang").classes("text-sm font-semibold qd-muted")
            ui.markdown(card.back).classes("text-base")
            ui.separator()
            ui.label(
                f"Pengulangan: {card.stats.repetitions} · "
                f"Interval: {card.stats.interval_days} hari · "
                f"Faktor kemudahan: {card.stats.ease_factor:.2f} · "
                f"Jumlah lupa: {card.stats.lapses}"
            ).classes("text-xs qd-muted")
            ui.button("Tutup", on_click=dialog.close).props("flat")
        dialog.open()

    def delete_card(deck_id: str, card_id: str) -> None:
        try:
            actions.delete_card(deck_id, card_id)
        except ValueError as error:
            notify_error(error)
            return
        ui.notify("Kartu berhasil dihapus.", type="positive")
        ctx.refresh("cards", "decks")

    def render_card_list() -> None:
        deck_id = ctx.state.card_deck_id
        if not deck_id:
            empty_state("Buat atau pilih dek terlebih dahulu.", "style")
            return
        try:
            deck = actions.get_deck(deck_id)
        except ValueError as error:
            empty_state(str(error), "error")
            return

        now = datetime.now(timezone.utc)
        query = (ctx.state.search or "").strip().casefold()
        filtered = [
            card
            for card in deck.cards
            if (
                not query
                or query in card.front.casefold()
                or query in card.back.casefold()
            )
            and (
                not ctx.state.due_only
                or parse_utc(card.stats.next_review) <= now
            )
        ]

        max_page = max(0, (len(filtered) - 1) // _PAGE_SIZE)
        page = min(max(0, ctx.state.card_page), max_page)
        ctx.state.card_page = page
        visible_cards = filtered[page * _PAGE_SIZE : (page + 1) * _PAGE_SIZE]

        ui.label(
            f"{len(filtered)} hasil · halaman {page + 1}/{max_page + 1}"
        ).classes("text-xs qd-muted")

        if not filtered:
            empty_state(
                "Tidak ada kartu yang cocok dengan pencarian/filter.", "search_off"
            )
            return

        for card in visible_cards:
            with ui.card().classes("w-full qd-card").props("flat bordered"):
                with ui.row().classes("w-full items-center justify-between gap-2"):
                    with ui.element("div").classes(
                        "qd-clamp-3 min-w-0 flex-grow"
                    ):
                        ui.markdown(card.front)
                    with ui.row().classes("gap-1"):
                        ui.button(
                            icon="visibility",
                            on_click=lambda item=card: show_card_details(item),
                        ).props(
                            'flat round dense aria-label="Detail kartu"'
                        ).tooltip("Detail")
                        ui.button(
                            icon="delete",
                            on_click=lambda item=card, current_deck=deck: (
                                ask_confirmation(
                                    "Hapus kartu yang dipilih?",
                                    lambda: delete_card(current_deck.id, item.id),
                                )
                            ),
                        ).props(
                            'flat round dense color=negative aria-label="Hapus kartu"'
                        ).tooltip("Hapus")

        with ui.row().classes("w-full items-center justify-center gap-2 mt-2"):
            ui.button(
                "Sebelumnya",
                icon="chevron_left",
                on_click=lambda: change_card_page(ctx, -1),
            ).props("flat").set_enabled(page > 0)
            ui.label(f"{page + 1} / {max_page + 1}").classes("text-sm")
            ui.button(
                "Berikutnya",
                icon="chevron_right",
                on_click=lambda: change_card_page(ctx, 1),
            ).props("flat").set_enabled(page < max_page)

    with ui.column().classes("w-full gap-3 mt-2"):
        @ui.refreshable
        def card_list() -> None:
            render_card_list()

        card_list()

    ctx.refreshers["cards"] = card_list.refresh


def change_card_page(ctx: WebContext, offset: int) -> None:
    ctx.state.card_page += offset
    ctx.refresh("cards")


def _set_add_deck(ctx: WebContext, value: str | None) -> None:
    if ctx.syncing:
        return
    ctx.state.add_deck_id = value


def _set_card_deck(ctx: WebContext, value: str | None) -> None:
    if ctx.syncing:
        return
    ctx.state.card_deck_id = value
    ctx.state.card_page = 0
    ctx.refresh("cards")


def _set_search(ctx: WebContext, value: str | None) -> None:
    if ctx.syncing:
        return
    ctx.state.search = value or ""
    ctx.state.card_page = 0
    ctx.refresh("cards")


def _set_due_only(ctx: WebContext, value: bool) -> None:
    if ctx.syncing:
        return
    ctx.state.due_only = bool(value)
    ctx.state.card_page = 0
    ctx.refresh("cards")
