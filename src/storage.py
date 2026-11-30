from pathlib import Path

from tinydb import Query, TinyDB

from src.models import Deck


class TinyDBDeckRepository:
    def __init__(self, db_path: str | Path = "data/database.json"):
        path = Path(db_path)
        path.parent.mkdir(parents=True, exist_ok=True)
        self._db = TinyDB(path, indent=2)
        self._table = self._db.table("decks")
        self._query = Query()

    def get_all_decks(self) -> list[Deck]:
        return [Deck.from_dict(document) for document in self._table.all()]

    def get_deck_by_id(self, deck_id: str) -> Deck | None:
        document = self._table.get(self._query.id == deck_id)
        return Deck.from_dict(document) if document else None

    def get_deck_by_name(self, name: str) -> Deck | None:
        target = name.strip().casefold()
        document = self._table.get(
            self._query.name.test(lambda value: value.strip().casefold() == target)
        )
        return Deck.from_dict(document) if document else None

    def save_deck(self, deck: Deck) -> None:
        existing = self.get_deck_by_name(deck.name)
        if existing is not None and existing.id != deck.id:
            raise ValueError(f"Dek dengan nama {deck.name!r} sudah ada.")
        self._table.upsert(deck.to_dict(), self._query.id == deck.id)

    def delete_deck(self, deck_id: str) -> bool:
        removed = self._table.remove(self._query.id == deck_id)
        return bool(removed)

    def close(self) -> None:
        self._db.close()
