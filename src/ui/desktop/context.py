from __future__ import annotations

from collections.abc import Callable

from src.services.application_service import QuickdrawActions
from src.ui.desktop.state import DesktopState


class DesktopContext:
    """Shared application state and cross-view coordination."""

    def __init__(self, app, actions: QuickdrawActions) -> None:
        self.app = app
        self.actions = actions
        self.ai_service = actions.ai_service
        self.state = DesktopState()
        self.views: dict[str, object] = {}
        self.callbacks: dict[str, Callable[[], None]] = {}
        self.import_deck_entry = None

    def register(self, key: str, view) -> None:
        self.views[key] = view

    def refresh(self, *names: str) -> None:
        for name in names:
            view = self.views.get(name)
            if view is not None:
                view.refresh()

    def notify(self, message: str, kind: str = "info") -> None:
        self.app.toast(message, kind)

    def open_cards(self, deck_id: str) -> None:
        self.state.card_deck_id = deck_id
        self.state.card_page = 0
        self.app.show_view("cards")

    def open_study(self, deck_id: str) -> None:
        self.state.study_deck_id = deck_id
        self.state.study.reset()
        self.app.show_view("study")
        starter = self.callbacks.get("start_study")
        if starter is not None:
            starter()
