from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from statistics import mean
from typing import Callable

from src.models import Card, Deck
from src.repository import DeckRepository
from src.utils.helpers import parse_utc

RATING_QUALITY = {1: 1, 2: 3, 3: 4, 4: 5}


@dataclass(frozen=True)
class DeckStats:
    total_cards: int
    new_cards: int
    due_today: int
    learning_cards: int
    mastered_cards: int
    average_ease_factor: float
    total_lapses: int


class StudyService:
    def __init__(
        self,
        repository: DeckRepository,
        clock: Callable[[], datetime] | None = None,
    ):
        self._repository = repository
        self._clock = clock or (lambda: datetime.now(timezone.utc))

    def due_cards(self, deck: Deck) -> list[Card]:
        now = self._now()
        return [
            card
            for card in deck.cards
            if parse_utc(card.stats.next_review) <= now
        ]

    def review_card(self, deck_id: str, card_id: str, rating: int) -> Card:
        if rating not in RATING_QUALITY:
            raise ValueError("Penilaian harus antara 1 (Ulangi) dan 4 (Mudah).")
        deck = self._repository.get_deck_by_id(deck_id)
        if deck is None:
            raise ValueError(f"Dek dengan ID {deck_id!r} tidak ditemukan.")
        card = next((item for item in deck.cards if item.id == card_id), None)
        if card is None:
            raise ValueError(
                f"Kartu dengan ID {card_id!r} tidak ditemukan di dek {deck.name!r}."
            )

        quality = RATING_QUALITY[rating]
        stats = card.stats
        if quality < 3:
            stats.lapses += 1
            stats.repetitions = 0
            stats.interval_days = 0
            stats.ease_factor = max(1.3, stats.ease_factor - 0.20)
        else:
            if stats.repetitions == 0:
                interval = 1
            elif stats.repetitions == 1:
                interval = 6
            else:
                interval = round(stats.interval_days * stats.ease_factor)
            if rating == 2:
                interval = max(1, round(interval * 0.8))
            elif rating == 4:
                interval = round(interval * 1.3)
            stats.interval_days = interval
            stats.repetitions += 1
            stats.ease_factor = max(
                1.3,
                stats.ease_factor
                + (
                    0.1
                    - (5 - quality)
                    * (0.08 + (5 - quality) * 0.02)
                ),
            )

        stats.next_review = (
            self._now() + timedelta(days=stats.interval_days)
        ).isoformat()
        self._repository.save_deck(deck)
        return card

    def deck_stats(self, deck: Deck) -> DeckStats:
        now = self._now()
        cards = deck.cards
        return DeckStats(
            total_cards=len(cards),
            new_cards=sum(
                card.stats.repetitions == 0 and card.stats.lapses == 0
                for card in cards
            ),
            due_today=sum(parse_utc(card.stats.next_review) <= now for card in cards),
            learning_cards=sum(
                card.stats.repetitions > 0 and card.stats.interval_days < 21
                for card in cards
            ),
            mastered_cards=sum(card.stats.interval_days >= 21 for card in cards),
            average_ease_factor=(
                mean(card.stats.ease_factor for card in cards) if cards else 2.5
            ),
            total_lapses=sum(card.stats.lapses for card in cards),
        )

    def _now(self) -> datetime:
        current = self._clock()
        if current.tzinfo is None:
            current = current.replace(tzinfo=timezone.utc)
        return current.astimezone(timezone.utc)
