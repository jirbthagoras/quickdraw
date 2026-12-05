from collections.abc import Callable

from nicegui import ui

from src.services.application_service import QuickdrawActions


def notify_error(error: Exception) -> None:
    ui.notify(str(error), type="negative")


def ask_confirmation(
    message: str,
    action: Callable[[], None],
    *,
    confirm_label: str = "Ya, lanjutkan",
    confirm_color: str = "negative",
) -> None:
    with ui.dialog() as dialog, ui.card().classes("w-96 max-w-full qd-card"):
        ui.label(message).classes("text-base")
        with ui.row().classes("w-full justify-end gap-2"):
            ui.button("Kembali", on_click=dialog.close).props("flat")

            def confirm() -> None:
                dialog.close()
                action()

            ui.button(confirm_label, on_click=confirm).props(
                f"color={confirm_color} unelevated"
            )
    dialog.open()


def deck_options(actions: QuickdrawActions) -> dict[str, str]:
    return {deck.id: deck.name for deck in actions.list_decks()}


def render_metric(label: str, value: str | int) -> None:
    with ui.card().classes("qd-card px-3 py-2").props("flat bordered"):
        ui.label(str(value)).classes("text-xl font-bold text-primary leading-tight")
        ui.label(label).classes("text-xs qd-muted")


def empty_state(message: str, icon: str = "inbox") -> None:
    with ui.card().classes("w-full qd-card").props("flat bordered"):
        with ui.row().classes("items-center gap-3 py-2"):
            ui.icon(icon, size="md").classes("qd-muted")
            ui.label(message).classes("qd-muted")
