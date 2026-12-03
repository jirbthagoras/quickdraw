from pathlib import Path
from dataclasses import dataclass

from src.models import Card, Deck
from src.repository import DeckRepository
from src.services.ai_service import AIService
from src.services.io_service import import_markdown, import_markdown_text, parse_markdown_cards
from src.services.study_service import DeckStats, StudyService


@dataclass(frozen=True)
class MarkdownImportPreview:
    total_cards: int
    new_cards: list[Card]
    duplicate_count: int


class QuickdrawActions:
    def __init__(
        self,
        repository: DeckRepository,
        study_service: StudyService,
        ai_service: AIService,
    ) -> None:
        self.repository = repository
        self.study_service = study_service
        self.ai_service = ai_service

    def list_decks(self) -> list[Deck]:
        return self.repository.get_all_decks()

    def get_deck(self, deck_id: str) -> Deck:
        deck = self.repository.get_deck_by_id(deck_id)
        if deck is None:
            raise ValueError(f"Dek dengan ID {deck_id!r} tidak ditemukan.")
        return deck

    def create_deck(self, name: str) -> Deck:
        normalized_name = name.strip()
        if not normalized_name:
            raise ValueError("Nama dek tidak boleh kosong.")
        if self.repository.get_deck_by_name(normalized_name) is not None:
            raise ValueError("Dek dengan nama tersebut sudah ada.")
        deck = Deck(name=normalized_name)
        self.repository.save_deck(deck)
        return deck

    def delete_deck(self, deck_id: str) -> bool:
        return self.repository.delete_deck(deck_id)

    def deck_stats(self, deck: Deck) -> DeckStats:
        return self.study_service.deck_stats(deck)

    def add_card(self, deck_id: str, front: str, back: str) -> Card:
        deck = self.get_deck(deck_id)
        if not front.strip() or not back.strip():
            raise ValueError("Sisi depan dan sisi belakang tidak boleh kosong.")
        card = Card(front=front.strip(), back=back.strip())
        deck.cards.append(card)
        self.repository.save_deck(deck)
        return card

    def delete_card(self, deck_id: str, card_id: str) -> Card:
        deck = self.get_deck(deck_id)
        card = next((item for item in deck.cards if item.id == card_id), None)
        if card is None:
            raise ValueError("Kartu tidak ditemukan di dek tersebut.")
        deck.cards.remove(card)
        self.repository.save_deck(deck)
        return card

    def import_markdown_file(
        self, path: str | Path, deck_name: str
    ) -> tuple[Deck, int]:
        return import_markdown(path, deck_name, self.repository)

    def import_markdown_content(
        self, content: str, deck_name: str
    ) -> tuple[Deck, int]:
        return import_markdown_text(content, deck_name, self.repository)

    def preview_markdown_import(
        self, content: str, deck_name: str
    ) -> MarkdownImportPreview:
        if not deck_name.strip():
            raise ValueError("Nama dek tidak boleh kosong.")
        parsed_cards = parse_markdown_cards(content)
        deck = self.repository.get_deck_by_name(deck_name.strip())
        seen_fronts = {card.front for card in deck.cards} if deck else set()
        new_cards: list[Card] = []
        duplicate_count = 0
        for front, back in parsed_cards:
            if front in seen_fronts:
                duplicate_count += 1
            else:
                new_cards.append(Card(front=front, back=back))
                seen_fronts.add(front)
        return MarkdownImportPreview(
            total_cards=len(parsed_cards),
            new_cards=new_cards,
            duplicate_count=duplicate_count,
        )

    def generate_deck(
        self, topic: str, deck_name: str, card_count: int, api_key: str
    ) -> Deck:
        return self.ai_service.generate_deck(topic, deck_name, card_count, api_key)

    def save_generated_deck(self, generated_deck: Deck) -> tuple[Deck, int]:
        existing = self.repository.get_deck_by_name(generated_deck.name)
        if existing is None:
            self.repository.save_deck(generated_deck)
            return generated_deck, len(generated_deck.cards)

        existing_fronts = {card.front for card in existing.cards}
        new_cards = []
        for card in generated_deck.cards:
            if card.front not in existing_fronts:
                new_cards.append(card)
                existing_fronts.add(card.front)
        existing.cards.extend(new_cards)
        if new_cards:
            self.repository.save_deck(existing)
        return existing, len(new_cards)

    def review_card(self, deck_id: str, card_id: str, rating: int) -> Card:
        return self.study_service.review_card(deck_id, card_id, rating)

    def due_cards(self, deck: Deck) -> list[Card]:
        return self.study_service.due_cards(deck)
