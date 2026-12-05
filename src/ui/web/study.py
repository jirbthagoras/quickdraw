from nicegui import ui
from nicegui.events import KeyEventArguments

from src.ui.web.common import deck_options, empty_state, notify_error
from src.ui.web.context import WebContext

_RATINGS = (
    (1, "Ulangi", "negative"),
    (2, "Sulit", "warning"),
    (3, "Baik", "positive"),
    (4, "Mudah", "primary"),
)
_RATING_LABELS = {value: label for value, label, _ in _RATINGS}


def build_panel(ctx: WebContext) -> None:
    actions = ctx.actions
    options = deck_options(actions)
    if ctx.state.study_deck_id not in options:
        ctx.state.study_deck_id = next(iter(options), None)

    with ui.column().classes("w-full gap-1"):
        ui.label("Sesi belajar").classes("text-2xl font-semibold")
        ui.label("Fokus pada satu kartu. Tekan Spasi untuk membuka jawaban.").classes(
            "text-sm qd-muted"
        )

    study_selector = (
        ui.select(options, label="Pilih dek", value=ctx.state.study_deck_id)
        .props("outlined dense")
        .classes("w-full")
    )
    ctx.selectors["study"] = study_selector
    study_selector.on_value_change(lambda e: _set_study_deck(ctx, e.value))

    with ui.column().classes("w-full gap-3 mt-2"):
        @ui.refreshable
        def study_panel() -> None:
            render_session(ctx)

        study_panel()

    ctx.refreshers["study"] = study_panel.refresh
    ctx.callbacks["start_study"] = lambda: start_study(ctx)

    ui.keyboard(on_key=lambda e: handle_key(ctx, e))


def start_study(ctx: WebContext) -> None:
    deck_id = ctx.state.study_deck_id
    if not deck_id:
        ui.notify("Pilih dek terlebih dahulu.", type="warning")
        return
    try:
        deck = ctx.actions.get_deck(deck_id)
    except ValueError as error:
        notify_error(error)
        return
    session = ctx.state.study
    session.reset()
    due_cards = ctx.actions.due_cards(deck)
    if not due_cards:
        ui.notify("Tidak ada kartu yang jatuh tempo.", type="positive")
        ctx.refresh("study")
        return
    session.deck_id = deck_id
    session.cards = due_cards
    ctx.refresh("study")


def reveal_answer(ctx: WebContext) -> None:
    session = ctx.state.study
    if session.current() is None or session.revealed:
        return
    session.revealed = True
    ctx.refresh("study")


def rate_card(ctx: WebContext, rating: int) -> None:
    session = ctx.state.study
    card = session.current()
    deck_id = ctx.state.study_deck_id
    if card is None or not deck_id or not session.revealed:
        return
    try:
        ctx.actions.review_card(deck_id, card.id, rating)
    except ValueError as error:
        notify_error(error)
        return
    session.ratings.append(rating)
    session.index += 1
    session.revealed = False
    if session.index >= len(session.cards):
        session.finished = True
    ctx.refresh("study", "decks")


def stop_study(ctx: WebContext) -> None:
    ctx.state.study.reset()
    ui.notify("Sesi dihentikan. Penilaian sebelumnya tetap tersimpan.")
    ctx.refresh("study")


def handle_key(ctx: WebContext, event: KeyEventArguments) -> None:
    if not event.action.keydown:
        return
    if ctx.tabs is not None and ctx.tabs.value is not ctx.tabs_by_key.get("study"):
        return
    session = ctx.state.study
    if not session.active:
        return
    if event.key.space:
        reveal_answer(ctx)
    elif event.key.escape:
        stop_study(ctx)
    elif session.revealed and event.key.number in _RATING_LABELS:
        rate_card(ctx, int(event.key.number))


def render_session(ctx: WebContext) -> None:
    session = ctx.state.study
    deck_id = ctx.state.study_deck_id

    if not deck_id:
        empty_state("Buat dek terlebih dahulu untuk memulai sesi.", "school")
        return

    if session.finished:
        _render_summary(ctx)
        return

    if not session.cards:
        with ui.card().classes("w-full qd-card qd-hero items-center justify-center"):
            with ui.column().classes("items-center gap-3 py-6"):
                ui.icon("school", size="lg").classes("text-primary")
                ui.label("Siap untuk belajar?").classes("text-lg font-semibold")
                ui.label(
                    "Sesi hanya menampilkan kartu yang sudah jatuh tempo."
                ).classes("text-sm qd-muted")
                ui.button(
                    "Mulai sesi belajar",
                    icon="play_arrow",
                    on_click=lambda: start_study(ctx),
                ).props("unelevated")
        return

    card = session.current()
    if card is None:
        session.finished = True
        _render_summary(ctx)
        return

    total = len(session.cards)
    with ui.row().classes("w-full items-center justify-between"):
        ui.label(f"Kartu {session.index + 1} dari {total}").classes(
            "text-sm qd-muted"
        )
        ui.button(
            "Akhiri sesi",
            icon="stop",
            on_click=lambda: stop_study(ctx),
        ).props("flat dense")

    ui.linear_progress(
        value=session.index / total if total else 0,
        show_value=False,
    ).props("rounded").classes("w-full")

    with ui.card().classes(
        "w-full qd-card qd-hero flex flex-col justify-center p-6"
    ).props("flat bordered"):
        ui.markdown(card.front).classes("text-xl font-medium")
        if session.revealed:
            ui.separator()
            with ui.element("div").classes("qd-reveal"):
                ui.markdown(card.back).classes("text-lg")

    if session.revealed:
        ui.label("Bagaimana ingatan Anda?").classes("font-medium")
        with ui.row().classes("w-full gap-2 flex-wrap"):
            for rating, label, color in _RATINGS:
                ui.button(
                    f"{rating} · {label}",
                    on_click=lambda value=rating: rate_card(ctx, value),
                ).props(f"color={color} unelevated").classes("flex-grow")
        ui.label("Tip: tekan 1–4 untuk menilai, Esc untuk mengakhiri.").classes(
            "text-xs qd-muted"
        )
    else:
        with ui.row().classes("w-full gap-2"):
            ui.button(
                "Lihat jawaban",
                icon="visibility",
                on_click=lambda: reveal_answer(ctx),
            ).props("unelevated").classes("flex-grow")
            ui.button(
                "Akhiri",
                on_click=lambda: stop_study(ctx),
            ).props("flat")
        ui.label("Tip: tekan Spasi untuk membuka jawaban.").classes(
            "text-xs qd-muted"
        )


def _render_summary(ctx: WebContext) -> None:
    session = ctx.state.study
    counts = {rating: session.ratings.count(rating) for rating in _RATING_LABELS}
    with ui.card().classes("w-full qd-card").props("flat bordered"):
        with ui.column().classes("w-full items-center gap-3 py-6"):
            ui.icon("check_circle", size="lg").classes("text-positive")
            ui.label("Sesi belajar selesai").classes("text-lg font-semibold")
            ui.label("Kemajuan sudah disimpan.").classes("text-sm qd-muted")
            with ui.element("div").classes("qd-grid-metrics w-full max-w-md"):
                for rating, label, _ in _RATINGS:
                    with ui.card().classes("qd-card px-3 py-2").props(
                        "flat bordered"
                    ):
                        ui.label(str(counts[rating])).classes(
                            "text-xl font-bold text-primary leading-tight"
                        )
                        ui.label(label).classes("text-xs qd-muted")
            with ui.row().classes("gap-2"):
                ui.button(
                    "Mulai sesi baru",
                    icon="replay",
                    on_click=lambda: start_study(ctx),
                ).props("unelevated")
                ui.button(
                    "Kembali ke daftar dek",
                    icon="style",
                    on_click=lambda: ctx.switch_tab("decks"),
                ).props("flat")


def _set_study_deck(ctx: WebContext, value: str | None) -> None:
    if ctx.syncing:
        return
    ctx.state.study_deck_id = value
    ctx.state.study.reset()
    ctx.refresh("study")
