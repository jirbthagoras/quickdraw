from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
import uuid


def now_utc_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def short_id() -> str:
    return uuid.uuid4().hex[:8]


@dataclass
class CardStats:
    repetitions: int = 0
    interval_days: int = 0
    ease_factor: float = 2.5
    next_review: str = field(default_factory=now_utc_iso)
    lapses: int = 0


@dataclass
class Card:
    front: str
    back: str
    id: str = field(default_factory=short_id)
    stats: CardStats = field(default_factory=CardStats)

    @classmethod
    def from_dict(cls, data: dict) -> "Card":
        return cls(
            id=data["id"],
            front=data["front"],
            back=data["back"],
            stats=CardStats(**data.get("stats", {})),
        )


@dataclass
class Deck:
    name: str
    id: str = field(default_factory=short_id)
    created_at: str = field(default_factory=now_utc_iso)
    cards: list[Card] = field(default_factory=list)

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict) -> "Deck":
        return cls(
            id=data["id"],
            name=data["name"],
            created_at=data["created_at"],
            cards=[Card.from_dict(card) for card in data.get("cards", [])],
        )
