from pathlib import Path
import re

from src.models import Card, Deck
from src.repository import DeckRepository

_FENCE_START = re.compile(r"^\s*(`{3,}|~{3,})")


def parse_markdown_cards(text: str) -> list[tuple[str, str]]:
    blocks: list[str] = []
    current: list[str] = []
    fence_character: str | None = None
    fence_length = 0

    for line in text.splitlines():
        fence_match = _FENCE_START.match(line)
        if fence_match:
            marker = fence_match.group(1)
            if fence_character is None:
                fence_character = marker[0]
                fence_length = len(marker)
            elif marker[0] == fence_character and len(marker) >= fence_length:
                fence_character = None
                fence_length = 0
            current.append(line)
            continue

        if fence_character is None and line.strip() == "***":
            blocks.append("\n".join(current))
            current = []
        else:
            current.append(line)
    blocks.append("\n".join(current))

    cards: list[tuple[str, str]] = []
    for index, block in enumerate(blocks, start=1):
        if not block.strip():
            continue
        front, separator, back = _split_card_block(block)
        if not separator:
            raise ValueError(
                f"Blok kartu {index} tidak memiliki pemisah '---'."
            )
        if not front.strip() or not back.strip():
            raise ValueError(
                f"Blok kartu {index} harus memiliki sisi depan dan sisi belakang."
            )
        cards.append((front.strip(), back.strip()))
    return cards


def _split_card_block(block: str) -> tuple[str, str | None, str]:
    lines: list[str] = []
    fence_character: str | None = None
    fence_length = 0
    for index, line in enumerate(block.splitlines()):
        fence_match = _FENCE_START.match(line)
        if fence_match:
            marker = fence_match.group(1)
            if fence_character is None:
                fence_character = marker[0]
                fence_length = len(marker)
            elif marker[0] == fence_character and len(marker) >= fence_length:
                fence_character = None
                fence_length = 0
        if fence_character is None and line.strip() == "---":
            return "\n".join(lines), "---", "\n".join(block.splitlines()[index + 1 :])
        lines.append(line)
    return block, None, ""


def import_markdown(
    path: str | Path,
    deck_name: str,
    repository: DeckRepository,
) -> tuple[Deck, int]:
    source = Path(path)
    if not source.is_file():
        raise FileNotFoundError(f"Berkas Markdown tidak ditemukan: {source}")
    return import_markdown_text(
        source.read_text(encoding="utf-8"),
        deck_name,
        repository,
    )


def import_markdown_text(
    text: str,
    deck_name: str,
    repository: DeckRepository,
) -> tuple[Deck, int]:
    parsed_cards = parse_markdown_cards(text)
    if not deck_name.strip():
        raise ValueError("Nama dek tidak boleh kosong.")

    deck = repository.get_deck_by_name(deck_name.strip())
    if deck is None:
        deck = Deck(name=deck_name.strip())
    existing_fronts = {card.front for card in deck.cards}
    added = 0
    for front, back in parsed_cards:
        if front not in existing_fronts:
            deck.cards.append(Card(front=front, back=back))
            existing_fronts.add(front)
            added += 1
    if added:
        repository.save_deck(deck)
    return deck, added
