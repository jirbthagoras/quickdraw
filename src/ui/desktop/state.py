from dataclasses import dataclass, field

from src.models import Card, Deck


@dataclass
class StudySession:
    deck_id: str | None = None
    cards: list[Card] = field(default_factory=list)
    index: int = 0
    revealed: bool = False
    ratings: list[int] = field(default_factory=list)
    finished: bool = False

    def reset(self) -> None:
        self.deck_id = None
        self.cards = []
        self.index = 0
        self.revealed = False
        self.ratings = []
        self.finished = False

    @property
    def active(self) -> bool:
        return bool(self.cards) or self.finished

    def current(self) -> Card | None:
        if 0 <= self.index < len(self.cards):
            return self.cards[self.index]
        return None


@dataclass
class DesktopState:
    card_page: int = 0
    search: str = ""
    due_only: bool = False
    card_deck_id: str | None = None
    add_deck_id: str | None = None
    study_deck_id: str | None = None
    study: StudySession = field(default_factory=StudySession)
    import_content: str = ""
    import_filename: str = ""
    import_deck_name: str = ""
    ai_deck: Deck | None = None
