from datetime import datetime, timezone
import json
from pathlib import Path
from io import StringIO
import tempfile
import unittest
from unittest.mock import patch

from httpx2 import TimeoutException
from google.genai.errors import APIError
from src.models import Card, Deck
from src.services.ai_service import AIService, AIServiceError
from src.services.io_service import import_markdown, parse_markdown_cards
from src.services.study_service import StudyService
from src.storage import TinyDBDeckRepository
from src.ui import display
from src.ui.menus import QuickdrawMenus
from rich.console import Console


class MemoryRepository:
    def __init__(self) -> None:
        self.decks: list[Deck] = []

    def get_all_decks(self) -> list[Deck]:
        return self.decks.copy()

    def get_deck_by_id(self, deck_id: str) -> Deck | None:
        return next((deck for deck in self.decks if deck.id == deck_id), None)

    def get_deck_by_name(self, name: str) -> Deck | None:
        return next(
            (deck for deck in self.decks if deck.name.casefold() == name.casefold()),
            None,
        )

    def save_deck(self, deck: Deck) -> None:
        existing = self.get_deck_by_id(deck.id)
        if existing is None:
            self.decks.append(deck)
        else:
            self.decks[self.decks.index(existing)] = deck

    def delete_deck(self, deck_id: str) -> bool:
        deck = self.get_deck_by_id(deck_id)
        if deck is None:
            return False
        self.decks.remove(deck)
        return True


class StudyServiceTests(unittest.TestCase):
    def setUp(self) -> None:
        self.now = datetime(2026, 11, 30, 0, 0, tzinfo=timezone.utc)
        self.repository = MemoryRepository()
        self.deck = Deck(
            name="Science",
            cards=[Card(front="Question", back="Answer")],
        )
        self.repository.save_deck(self.deck)
        self.service = StudyService(self.repository, clock=lambda: self.now)

    def test_again_is_due_immediately_and_resets_streak(self) -> None:
        card = self.deck.cards[0]
        card.stats.repetitions = 3
        card.stats.interval_days = 12

        updated = self.service.review_card(self.deck.id, card.id, 1)

        self.assertEqual(updated.stats.repetitions, 0)
        self.assertEqual(updated.stats.interval_days, 0)
        self.assertEqual(updated.stats.lapses, 1)
        self.assertEqual(updated.stats.ease_factor, 2.3)
        self.assertEqual(self.service.due_cards(self.deck), [card])

    def test_good_sets_first_review_interval_and_saves(self) -> None:
        card = self.deck.cards[0]

        self.service.review_card(self.deck.id, card.id, 3)

        saved = self.repository.get_deck_by_id(self.deck.id)
        self.assertIsNotNone(saved)
        assert saved is not None
        self.assertEqual(saved.cards[0].stats.interval_days, 1)
        self.assertEqual(saved.cards[0].stats.repetitions, 1)
        self.assertEqual(saved.cards[0].stats.ease_factor, 2.5)

    def test_invalid_rating_is_rejected(self) -> None:
        with self.assertRaises(ValueError):
            self.service.review_card(self.deck.id, self.deck.cards[0].id, 5)


class MarkdownImportTests(unittest.TestCase):
    def test_dividers_inside_fenced_code_are_preserved(self) -> None:
        markdown = (
            "Show a horizontal rule\n---\n"
            "```markdown\n---\n***\n```\n"
            "***\nSecond front\n---\nSecond back\n"
        )

        self.assertEqual(
            parse_markdown_cards(markdown),
            [
                ("Show a horizontal rule", "```markdown\n---\n***\n```"),
                ("Second front", "Second back"),
            ],
        )

    def test_import_appends_cards_and_skips_exact_front_duplicates(self) -> None:
        repository = MemoryRepository()
        original = Deck(
            name="Biology",
            cards=[Card(front="Existing", back="Original answer")],
        )
        repository.save_deck(original)
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "biology.md"
            path.write_text(
                "Existing\n---\nReplacement\n***\nNew card\n---\nNew answer\n",
                encoding="utf-8",
            )

            deck, added = import_markdown(path, "biology", repository)

        self.assertEqual(added, 1)
        self.assertEqual(len(deck.cards), 2)
        self.assertEqual(deck.cards[0].back, "Original answer")
        self.assertEqual(deck.cards[1].front, "New card")


class StorageTests(unittest.TestCase):
    def test_decks_round_trip_and_names_are_case_insensitive(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            repository = TinyDBDeckRepository(Path(directory) / "database.json")
            try:
                original = Deck(
                    name="History",
                    cards=[Card(front="When?", back="Yesterday.")],
                )
                repository.save_deck(original)

                loaded = repository.get_deck_by_name("  hIsToRy ")

                self.assertIsNotNone(loaded)
                assert loaded is not None
                self.assertEqual(loaded.id, original.id)
                self.assertEqual(loaded.cards[0].front, "When?")
                with self.assertRaises(ValueError):
                    repository.save_deck(Deck(name="HISTORY"))
            finally:
                repository.close()


class AIGenerationPreviewTests(unittest.TestCase):
    def test_generation_uses_the_currently_supported_model(self) -> None:
        response = type(
            "Response",
            (),
            {
                "text": json.dumps(
                    {
                        "cards": [
                            {"front": f"Question {index}", "back": f"Answer {index}"}
                            for index in range(5)
                        ]
                    }
                )
            },
        )()
        client = type("Client", (), {})()
        client.models = type("Models", (), {})()
        client.models.generate_content = unittest.mock.Mock(return_value=response)
        service = AIService()

        with patch("src.services.ai_service.genai.Client", return_value=client) as client_factory:
            service.generate_deck("Golang", "Golang Basics", 5, "test-key")

        http_options = client_factory.call_args.kwargs.get("http_options")
        self.assertIsNotNone(http_options)
        self.assertEqual(http_options.timeout, 60_000)
        self.assertEqual(
            client.models.generate_content.call_args.kwargs["model"],
            service.model_name,
        )
        self.assertIn(
            "bahasa Indonesia",
            client.models.generate_content.call_args.kwargs["contents"],
        )

    def test_generation_timeout_becomes_a_clear_application_error(self) -> None:
        client = type("Client", (), {})()
        client.models = type("Models", (), {})()
        client.models.generate_content = unittest.mock.Mock(
            side_effect=TimeoutException("request timed out")
        )

        with patch("src.services.ai_service.genai.Client", return_value=client):
            with self.assertRaisesRegex(AIServiceError, "batas waktu"):
                AIService().generate_deck("Golang", "Golang Basics", 5, "test-key")

    def test_api_deadline_error_is_reported_in_indonesian(self) -> None:
        client = type("Client", (), {})()
        client.models = type("Models", (), {})()
        client.models.generate_content = unittest.mock.Mock(
            side_effect=APIError(
                504,
                {
                    "error": {
                        "message": "Deadline expired before operation could complete.",
                        "status": "DEADLINE_EXCEEDED",
                    }
                },
            )
        )

        with patch("src.services.ai_service.genai.Client", return_value=client):
            with self.assertRaisesRegex(AIServiceError, "batas waktu") as raised:
                AIService().generate_deck("Golang", "Golang Basics", 5, "test-key")

        self.assertIn("HTTP 504", str(raised.exception))
        self.assertNotIn("Deadline expired", str(raised.exception))

    def test_generated_deck_is_not_saved_without_confirmation(self) -> None:
        repository = MemoryRepository()
        generated = Deck(
            name="Physics",
            cards=[Card(front=f"Question {index}", back=f"Answer {index}") for index in range(5)],
        )

        class FakeAIService:
            @staticmethod
            def configured_api_key() -> str:
                return "test-key"

            @staticmethod
            def generate_deck(topic, deck_name, card_count, api_key) -> Deck:
                return generated

        menus = QuickdrawMenus(
            repository=repository,
            study_service=StudyService(repository),
            ai_service=FakeAIService(),
        )
        events: list[str] = []

        def preview(*args, **kwargs) -> None:
            events.append("preview")

        def confirm(*args, **kwargs) -> bool:
            events.append("confirm")
            return False

        with (
            patch("src.ui.menus.Prompt.ask", side_effect=["Motion", "Physics"]),
            patch("src.ui.menus.IntPrompt.ask", return_value=5),
            patch("src.ui.menus.display.preview_cards", side_effect=preview),
            patch("src.ui.menus.Confirm.ask", side_effect=confirm),
        ):
            menus.ai_menu()

        self.assertEqual(events, ["preview", "confirm"])
        self.assertEqual(repository.get_all_decks(), [])

    def test_generated_deck_is_saved_only_after_preview_and_confirmation(self) -> None:
        repository = MemoryRepository()
        generated = Deck(
            name="Physics",
            cards=[
                Card(front=f"Question {index}", back=f"Answer {index}")
                for index in range(5)
            ],
        )

        class FakeAIService:
            @staticmethod
            def configured_api_key() -> str:
                return "test-key"

            @staticmethod
            def generate_deck(topic, deck_name, card_count, api_key) -> Deck:
                return generated

        menus = QuickdrawMenus(
            repository=repository,
            study_service=StudyService(repository),
            ai_service=FakeAIService(),
        )
        events: list[str] = []

        def preview(*args, **kwargs) -> None:
            events.append("preview")

        def confirm(*args, **kwargs) -> bool:
            events.append("confirm")
            return True

        with (
            patch("src.ui.menus.Prompt.ask", side_effect=["Motion", "Physics"]),
            patch("src.ui.menus.IntPrompt.ask", return_value=5),
            patch("src.ui.menus.display.console.status"),
            patch("src.ui.menus.display.preview_cards", side_effect=preview),
            patch("src.ui.menus.Confirm.ask", side_effect=confirm),
        ):
            menus.ai_menu()

        self.assertEqual(events, ["preview", "confirm"])
        self.assertEqual(repository.get_all_decks(), [generated])


class StudyMenuTests(unittest.TestCase):
    def test_study_card_panel_does_not_stretch_to_terminal_width(self) -> None:
        output = StringIO()
        test_console = Console(file=output, width=80, force_terminal=False)

        with (
            patch.object(display, "console", test_console),
            patch.object(test_console, "input"),
        ):
            display.show_study_card(
                Card(front="Capital of Norway?", back="Oslo"), 1, 2
            )

        panel_borders = [
            line for line in output.getvalue().splitlines() if "─" in line
        ]
        self.assertTrue(panel_borders)
        self.assertLessEqual(max(map(len, panel_borders)), 72)

    def test_again_card_is_not_repeated_in_the_same_session(self) -> None:
        repository = MemoryRepository()
        deck = Deck(name="Geography", cards=[Card(front="Capital?", back="Oslo")])
        repository.save_deck(deck)
        menus = QuickdrawMenus(
            repository=repository,
            study_service=StudyService(repository),
            ai_service=object(),
        )

        with (
            patch.object(menus, "_choose_deck", return_value=deck),
            patch("src.ui.menus.display.show_study_card") as show_card,
            patch("src.ui.menus.Prompt.ask", return_value="1"),
        ):
            menus.study_menu()

        show_card.assert_called_once()
        self.assertEqual(deck.cards[0].stats.lapses, 1)


if __name__ == "__main__":
    unittest.main()
