from __future__ import annotations

from collections.abc import Callable

from nicegui import ui

from src.services.ai_service import AIService
from src.services.application_service import QuickdrawActions
from src.ui.web.common import deck_options
from src.ui.web.state import WebState

_SELECTOR_STATE = {
    "add": "add_deck_id",
    "card": "card_deck_id",
    "study": "study_deck_id",
}


class WebContext:
    """Per-client UI state and cross-panel coordination."""

    def __init__(self, actions: QuickdrawActions, ai_service: AIService) -> None:
        self.actions = actions
        self.ai_service = ai_service
        self.state = WebState()
        self.refreshers: dict[str, Callable[[], None]] = {}
        self.callbacks: dict[str, Callable[[], None]] = {}
        self.selectors: dict[str, ui.select] = {}
        self.syncing = False
        self.tabs: ui.tabs | None = None
        self.tabs_by_key: dict[str, ui.tab] = {}

    def refresh(self, *names: str) -> None:
        for name in names:
            refresher = self.refreshers.get(name)
            if refresher is not None:
                refresher()

    def sync_selectors(self) -> None:
        options = deck_options(self.actions)
        self.syncing = True
        try:
            for key, state_attr in _SELECTOR_STATE.items():
                selector = self.selectors.get(key)
                if selector is None:
                    continue
                selector.options = options
                current = getattr(self.state, state_attr)
                if current not in options:
                    current = next(iter(options), None)
                    setattr(self.state, state_attr, current)
                selector.value = current
                selector.update()
        finally:
            self.syncing = False

    def switch_tab(self, key: str) -> None:
        tab = self.tabs_by_key.get(key)
        if self.tabs is not None and tab is not None:
            self.tabs.value = tab

    def open_cards(self, deck_id: str) -> None:
        self.state.card_deck_id = deck_id
        self.state.card_page = 0
        self.switch_tab("cards")
        self.sync_selectors()
        self.refresh("cards")

    def open_study(self, deck_id: str) -> None:
        self.state.study_deck_id = deck_id
        self.state.study.reset()
        self.switch_tab("study")
        self.sync_selectors()
        starter = self.callbacks.get("start_study")
        if starter is not None:
            starter()
        else:
            self.refresh("study")
