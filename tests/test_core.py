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
from src.services.application_service import QuickdrawActions
from src.services.io_service import import_markdown, parse_markdown_cards
from src.services.study_service import StudyService
from src.storage import TinyDBDeckRepository
from src.ui import display
from src.ui.menus import QuickdrawMenus
from rich.console import Console


def setUpModule() -> None:
    display.console = Console(force_terminal=False)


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


class QuickdrawActionsTests(unittest.TestCase):
    def setUp(self) -> None:
        self.repository = MemoryRepository()
        self.ai_service = AIService()
        self.actions = QuickdrawActions(
            self.repository,
            StudyService(self.repository),
            self.ai_service,
        )

    def test_create_deck_normalizes_name_and_rejects_duplicate(self) -> None:
        deck = self.actions.create_deck("  Biology  ")

        self.assertEqual(deck.name, "Biology")
        with self.assertRaisesRegex(ValueError, "sudah ada"):
            self.actions.create_deck("biology")

    def test_add_and_delete_card_persist_changes(self) -> None:
        deck = self.actions.create_deck("Biology")

        card = self.actions.add_card(deck.id, "  Question  ", "  Answer  ")

        self.assertEqual((card.front, card.back), ("Question", "Answer"))
        self.assertEqual(
            self.actions.delete_card(deck.id, card.id),
            card,
        )
        self.assertEqual(self.actions.get_deck(deck.id).cards, [])

    def test_markdown_preview_reports_duplicates_without_saving(self) -> None:
        deck = self.actions.create_deck("Biology")
        self.actions.add_card(deck.id, "Existing", "Original")

        preview = self.actions.preview_markdown_import(
            "Existing\n---\nChanged\n***\nNew\n---\nAnswer\n***\nNew\n---\nAgain",
            "biology",
        )

        self.assertEqual(preview.total_cards, 3)
        self.assertEqual(preview.duplicate_count, 2)
        self.assertEqual([card.front for card in preview.new_cards], ["New"])
        self.assertEqual(len(self.actions.get_deck(deck.id).cards), 1)

    def test_import_markdown_content_saves_only_new_cards(self) -> None:
        deck = self.actions.create_deck("Biology")
        self.actions.add_card(deck.id, "Existing", "Original")

        imported, added = self.actions.import_markdown_content(
            "Existing\n---\nReplacement\n***\nNew\n---\nAnswer",
            "biology",
        )

        self.assertEqual(imported.id, deck.id)
        self.assertEqual(added, 1)
        self.assertEqual(
            [(card.front, card.back) for card in imported.cards],
            [("Existing", "Original"), ("New", "Answer")],
        )

    def test_save_generated_deck_merges_only_new_fronts(self) -> None:
        existing = self.actions.create_deck("Biology")
        self.actions.add_card(existing.id, "Existing", "Original")
        generated = Deck(
            name="biology",
            cards=[
                Card(front="Existing", back="Generated replacement"),
                Card(front="New", back="New answer"),
            ],
        )

        saved, added = self.actions.save_generated_deck(generated)

        self.assertEqual(saved.id, existing.id)
        self.assertEqual(added, 1)
        self.assertEqual(
            [(card.front, card.back) for card in saved.cards],
            [("Existing", "Original"), ("New", "New answer")],
        )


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
            return False

        with (
            patch(
                "src.ui.menus.Prompt.ask",
                side_effect=["Motion", "Physics", "5"],
            ),
            patch("src.ui.menus.display.preview_cards", side_effect=preview),
            patch.object(menus, "_ask_confirmation", side_effect=confirm),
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
            patch(
                "src.ui.menus.Prompt.ask",
                side_effect=["Motion", "Physics", "5"],
            ),
            patch("src.ui.menus.display.console.status"),
            patch("src.ui.menus.display.preview_cards", side_effect=preview),
            patch.object(menus, "_ask_confirmation", side_effect=confirm),
        ):
            menus.ai_menu()

        self.assertEqual(events, ["preview", "confirm"])
        self.assertEqual(repository.get_all_decks(), [generated])

    def test_generation_retry_reuses_inputs_and_preserves_preview_gate(self) -> None:
        repository = MemoryRepository()
        generated = Deck(
            name="Golang",
            cards=[
                Card(front=f"Pertanyaan {i}", back=f"Jawaban {i}")
                for i in range(5)
            ],
        )

        class FakeAIService:
            def __init__(self) -> None:
                self.calls: list[tuple[str, str, int, str]] = []

            @staticmethod
            def configured_api_key() -> str:
                return "test-key"

            def generate_deck(self, topic, deck_name, card_count, api_key) -> Deck:
                self.calls.append((topic, deck_name, card_count, api_key))
                if len(self.calls) == 1:
                    raise AIServiceError("sementara tidak tersedia")
                return generated

        ai_service = FakeAIService()
        menus = QuickdrawMenus(
            repository=repository,
            study_service=StudyService(repository),
            ai_service=ai_service,
        )

        with (
            patch(
                "src.ui.menus.Prompt.ask",
                side_effect=["Golang", "Golang", "4", "5", "c"],
            ),
            patch("src.ui.menus.display.console.status"),
            patch("src.ui.menus.display.preview_cards"),
            patch.object(menus, "_ask_confirmation", return_value=False),
        ):
            menus.ai_menu()

        self.assertEqual(
            ai_service.calls,
            [
                ("Golang", "Golang", 5, "test-key"),
                ("Golang", "Golang", 5, "test-key"),
            ],
        )
        self.assertEqual(repository.get_all_decks(), [])

    def test_entering_back_at_ai_topic_returns_without_generation(self) -> None:
        repository = MemoryRepository()

        class FakeAIService:
            @staticmethod
            def configured_api_key() -> str:
                return "test-key"

            def generate_deck(self, *args) -> Deck:
                raise AssertionError("generation should not start after backing out")

        menus = QuickdrawMenus(
            repository=repository,
            study_service=StudyService(repository),
            ai_service=FakeAIService(),
        )

        with patch("src.ui.menus.Prompt.ask", return_value=":kembali"):
            menus.ai_menu()

        self.assertEqual(repository.get_all_decks(), [])

    def test_back_at_ai_save_confirmation_discards_generated_deck(self) -> None:
        repository = MemoryRepository()
        generated = Deck(
            name="Golang",
            cards=[
                Card(front=f"Pertanyaan {i}", back=f"Jawaban {i}")
                for i in range(5)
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

        with (
            patch(
                "src.ui.menus.Prompt.ask",
                side_effect=["Golang", "Golang", "5", "0"],
            ),
            patch("src.ui.menus.display.console.status"),
            patch("src.ui.menus.display.preview_cards"),
        ):
            menus.ai_menu()

        self.assertEqual(repository.get_all_decks(), [])


class StudyMenuTests(unittest.TestCase):
    def test_study_card_panel_does_not_stretch_to_terminal_width(self) -> None:
        output = StringIO()
        test_console = Console(file=output, width=80, force_terminal=False)

        with (
            patch.object(display, "console", test_console),
            patch.object(test_console, "input", return_value=""),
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

    def test_session_can_stop_after_a_rating_and_keep_saved_progress(self) -> None:
        repository = MemoryRepository()
        deck = Deck(
            name="Geography",
            cards=[
                Card(front="Capital?", back="Oslo"),
                Card(front="Largest ocean?", back="Pacific"),
            ],
        )
        repository.save_deck(deck)
        menus = QuickdrawMenus(
            repository=repository,
            study_service=StudyService(repository),
            ai_service=object(),
        )

        with (
            patch.object(menus, "_choose_deck", return_value=deck),
            patch("src.ui.menus.display.show_study_card"),
            patch("src.ui.menus.Prompt.ask", side_effect=["3", "0"]),
        ):
            menus.study_menu()

        self.assertEqual(deck.cards[0].stats.repetitions, 1)
        self.assertEqual(deck.cards[1].stats.repetitions, 0)

    def test_back_before_revealing_stops_study_without_reviewing_card(self) -> None:
        output = StringIO()
        test_console = Console(file=output, width=80, force_terminal=False)
        with (
            patch.object(display, "console", test_console),
            patch.object(test_console, "input", return_value="0"),
        ):
            should_continue = display.show_study_card(
                Card(front="Pertanyaan", back="Jawaban"), 1, 1
            )

        self.assertFalse(should_continue)
        self.assertNotIn("Jawaban", output.getvalue())


class CardBrowsingUXTests(unittest.TestCase):
    def setUp(self) -> None:
        self.repository = MemoryRepository()
        self.menus = QuickdrawMenus(
            repository=self.repository,
            study_service=StudyService(self.repository),
            ai_service=object(),
        )
        self.deck = Deck(
            name="Dek contoh",
            cards=[
                Card(front=f"Pertanyaan {index}", back=f"Jawaban {index}")
                for index in range(1, 4)
            ],
        )

    def test_card_actions_select_by_visible_number_not_card_id(self) -> None:
        with (
            patch.object(self.menus, "_choose_deck", return_value=self.deck),
            patch("src.ui.menus.Prompt.ask", return_value="2"),
        ):
            selected = self.menus._choose_card()

        self.assertIsNotNone(selected)
        assert selected is not None
        self.assertEqual(selected, (self.deck, self.deck.cards[1]))

    def test_deck_picker_can_return_to_previous_menu(self) -> None:
        self.repository.save_deck(self.deck)

        with patch("src.ui.menus.Prompt.ask", return_value="0") as prompt:
            selected = self.menus._choose_deck()

        self.assertIsNone(selected)
        self.assertIn("0", prompt.call_args.kwargs["choices"])

    def test_card_list_zero_returns_to_previous_menu(self) -> None:
        with patch("src.ui.menus.Prompt.ask", return_value="0"):
            selected = self.menus._browse_cards(self.deck, selecting=True)

        self.assertIsNone(selected)

    def test_deck_name_back_token_does_not_create_a_deck(self) -> None:
        with patch(
            "src.ui.menus.Prompt.ask",
            side_effect=["2", ":kembali", "0"],
        ):
            self.menus.deck_menu()

        self.assertEqual(self.repository.get_all_decks(), [])

    def test_escaped_back_token_remains_valid_text_input(self) -> None:
        with patch("src.ui.menus.Prompt.ask", return_value=r"\:kembali"):
            text = self.menus._ask_text("Nama dek")

        self.assertEqual(text, ":kembali")

    def test_back_during_card_entry_discards_partial_card(self) -> None:
        self.repository.save_deck(self.deck)

        with (
            patch(
                "src.ui.menus.Prompt.ask",
                side_effect=["1", "1", "0"],
            ),
            patch(
                "src.ui.menus.display.console.input",
                side_effect=["Pertanyaan", ":selesai", "Jawaban", ":kembali"],
            ),
        ):
            self.menus.card_menu()

        self.assertEqual(len(self.deck.cards), 3)

    def test_back_during_markdown_file_selection_cancels_import(self) -> None:
        with (
            patch("src.ui.menus.discover_markdown_files", return_value=[]),
            patch("src.ui.menus.Prompt.ask", return_value=":kembali") as prompt,
        ):
            self.menus.import_menu()

        prompt.assert_called_once()
        self.assertEqual(self.repository.get_all_decks(), [])

    def test_delete_uses_the_selected_row_and_keeps_confirmation(self) -> None:
        self.repository.save_deck(self.deck)
        expected_remaining = [self.deck.cards[0], self.deck.cards[2]]

        with (
            patch(
                "src.ui.menus.Prompt.ask",
                side_effect=["4", "1", "2", "y", "0"],
            ) as prompt,
        ):
            self.menus.card_menu()

        self.assertTrue(
            any(
                call.kwargs.get("choices") == ["y", "n", "0", "q"]
                for call in prompt.call_args_list
            )
        )
        self.assertEqual(self.deck.cards, expected_remaining)

    def test_back_at_delete_confirmation_returns_without_deleting(self) -> None:
        self.repository.save_deck(self.deck)
        expected_cards = self.deck.cards.copy()

        with patch(
            "src.ui.menus.Prompt.ask",
            side_effect=["4", "1", "2", "0", "0"],
        ):
            self.menus.card_menu()

        self.assertEqual(self.deck.cards, expected_cards)

    def test_all_cards_command_does_not_open_an_external_pager(self) -> None:
        output = StringIO()
        test_console = Console(file=output, width=80, force_terminal=False)

        with (
            patch.object(display, "console", test_console),
            patch.object(test_console, "pager") as pager,
            patch("src.ui.menus.Prompt.ask", side_effect=["a", "q"]),
        ):
            self.menus._browse_cards(self.deck)

        pager.assert_not_called()
        self.assertIn("Perintah tidak dikenali", output.getvalue())

    def test_empty_search_shows_filter_status_and_no_empty_table(self) -> None:
        output = StringIO()
        test_console = Console(file=output, width=100, force_terminal=False)

        with (
            patch.object(display, "console", test_console),
            patch("src.ui.menus.display.show_card_table") as show_table,
            patch(
                "src.ui.menus.Prompt.ask",
                side_effect=["s", "tidak-ada", "q"],
            ),
        ):
            self.menus._browse_cards(self.deck)

        self.assertEqual(show_table.call_count, 1)
        self.assertIn("Hasil: 0 kartu", output.getvalue())
        self.assertIn("Filter aktif", output.getvalue())
        self.assertIn("Tidak ada kartu yang cocok", output.getvalue())

    def test_blank_search_clears_the_current_search(self) -> None:
        with (
            patch("src.ui.menus.display.show_card_table") as show_table,
            patch(
                "src.ui.menus.Prompt.ask",
                side_effect=["s", "tidak-ada", "s", "", "q"],
            ),
        ):
            self.menus._browse_cards(self.deck)

        self.assertEqual(show_table.call_count, 2)
        self.assertEqual(show_table.call_args.args[0], self.deck.cards)

    def test_dot_is_valid_multiline_content_and_token_finishes_input(self) -> None:
        with patch(
            "src.ui.menus.display.console.input",
            side_effect=["Pertanyaan", ".", ":selesai"],
        ):
            value = self.menus._multiline_input("Sisi depan")

        self.assertEqual(value, "Pertanyaan\n.")

    def test_escaped_completion_token_is_kept_as_content(self) -> None:
        with patch(
            "src.ui.menus.display.console.input",
            side_effect=[r"\:selesai", ":selesai"],
        ):
            value = self.menus._multiline_input("Sisi depan")

        self.assertEqual(value, ":selesai")

    def test_markdown_import_previews_only_five_new_cards(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "contoh.md"
            path.write_text(
                "\n***\n".join(
                    f"Pertanyaan {index}\n---\nJawaban {index}"
                    for index in range(7)
                ),
                encoding="utf-8",
            )
            self.repository.save_deck(
                Deck(
                    name="Dek baru",
                    cards=[Card(front="Pertanyaan 0", back="Jawaban lama")],
                )
            )
            output = StringIO()
            test_console = Console(file=output, width=100, force_terminal=False)
            with (
                patch("src.ui.menus.Path.cwd", return_value=Path(directory)),
                patch.object(display, "console", test_console),
                patch(
                    "src.ui.menus.discover_markdown_files",
                    return_value=[path],
                ),
                patch(
                    "src.ui.menus.Prompt.ask",
                    side_effect=["1", "Dek baru", "y"],
                ),
                patch("src.ui.menus.display.preview_cards") as preview,
            ):
                self.menus.import_menu()

        self.assertEqual(len(preview.call_args.args[0]), 5)
        imported_deck = self.repository.get_deck_by_name("Dek baru")
        self.assertIsNotNone(imported_deck)
        assert imported_deck is not None
        self.assertEqual(len(imported_deck.cards), 7)
        self.assertEqual(imported_deck.cards[0].back, "Jawaban lama")
        self.assertIn("Duplikat dilewati: 1", output.getvalue())


class DisplayTableTests(unittest.TestCase):
    def test_card_table_renders_all_headers(self) -> None:
        output = StringIO()
        test_console = Console(file=output, width=100, force_terminal=False)

        with patch.object(display, "console", test_console):
            display.show_card_table(
                [Card(front="Pertanyaan", back="Jawaban")]
            )

        self.assertIn("Depan", output.getvalue())
        self.assertIn("Belakang", output.getvalue())

    def test_deck_table_renders_all_headers(self) -> None:
        output = StringIO()
        test_console = Console(file=output, width=100, force_terminal=False)
        deck = Deck(name="Contoh", cards=[Card(front="Pertanyaan", back="Jawaban")])
        service = StudyService(MemoryRepository())

        with patch.object(display, "console", test_console):
            display.show_decks([deck], service.deck_stats)

        self.assertIn("Nama", output.getvalue())
        self.assertIn("Kartu", output.getvalue())

    def test_card_table_shows_page_local_numbers(self) -> None:
        output = StringIO()
        test_console = Console(file=output, width=100, force_terminal=False)

        with patch.object(display, "console", test_console):
            display.show_card_table(
                [
                    Card(front="Pertanyaan pertama", back="Jawaban pertama"),
                    Card(front="Pertanyaan kedua", back="Jawaban kedua"),
                ]
            )

        self.assertIn("No.", output.getvalue())
        self.assertIn("Pertanyaan pertama", output.getvalue())
        self.assertIn("Pertanyaan kedua", output.getvalue())

    def test_deck_and_card_menus_use_the_shared_rich_panel(self) -> None:
        for menu_method, title in (
            ("deck_menu", "KELOLA DEK"),
            ("card_menu", "KELOLA KARTU"),
        ):
            with self.subTest(title=title):
                output = StringIO()
                test_console = Console(file=output, width=80, force_terminal=False)
                repository = MemoryRepository()
                menus = QuickdrawMenus(
                    repository=repository,
                    study_service=StudyService(repository),
                    ai_service=object(),
                )

                with (
                    patch.object(display, "console", test_console),
                    patch("src.ui.menus.Prompt.ask", return_value="0"),
                ):
                    getattr(menus, menu_method)()

                self.assertIn(title, output.getvalue())
                self.assertIn("╭", output.getvalue())

    def test_card_number_opens_matching_card_on_active_page(self) -> None:
        repository = MemoryRepository()
        cards = [
            Card(front=f"Pertanyaan {index}", back=f"Jawaban {index}")
            for index in range(1, 23)
        ]
        deck = Deck(name="Dek contoh", cards=cards)
        menus = QuickdrawMenus(
            repository=repository,
            study_service=StudyService(repository),
            ai_service=object(),
        )

        with (
            patch("src.ui.menus.display.show_card_table") as show_table,
            patch("src.ui.menus.display.show_card_details") as show_details,
            patch("src.ui.menus.Prompt.ask", side_effect=["n", "2", "q"]),
        ):
            menus._browse_cards(deck)

        self.assertEqual(show_table.call_count, 3)
        self.assertEqual(show_table.call_args_list[1].args[0], cards[20:])
        self.assertEqual(show_details.call_args.args[0], cards[21])


class ResponsiveCliTests(unittest.TestCase):
    def test_narrow_card_table_drops_back_column_and_fits_width(self) -> None:
        output = StringIO()
        test_console = Console(file=output, width=40, force_terminal=False)
        card = Card(
            front="Pertanyaan yang cukup panjang untuk dipotong",
            back="Jawaban yang juga cukup panjang",
        )

        with patch.object(display, "console", test_console):
            display.show_card_table([card])

        rendered = output.getvalue()
        self.assertNotIn("Belakang", rendered)
        self.assertIn("Depan", rendered)
        for line in rendered.splitlines():
            self.assertLessEqual(len(line), 40)

    def test_begin_screen_does_not_emit_clear_codes_for_non_terminal(self) -> None:
        output = StringIO()
        test_console = Console(file=output, width=80, force_terminal=False)

        with patch.object(display, "console", test_console):
            display.begin_screen("Menu", "1 dek")

        self.assertNotIn("\x1b", output.getvalue())

    def test_study_session_shows_summary_counts(self) -> None:
        repository = MemoryRepository()
        deck = Deck(
            name="Geografi",
            cards=[
                Card(front="Ibu kota Norwegia?", back="Oslo"),
                Card(front="Samudra terluas?", back="Pasifik"),
            ],
        )
        repository.save_deck(deck)
        menus = QuickdrawMenus(
            repository=repository,
            study_service=StudyService(repository),
            ai_service=object(),
        )
        output = StringIO()
        test_console = Console(file=output, width=80, force_terminal=False)

        with (
            patch.object(display, "console", test_console),
            patch.object(menus, "_choose_deck", return_value=deck),
            patch(
                "src.ui.menus.display.show_study_card",
                return_value=True,
            ),
            patch("src.ui.menus.Prompt.ask", side_effect=["3", "4"]),
        ):
            menus.study_menu()

        rendered = output.getvalue()
        self.assertIn("Sesi selesai", rendered)
        self.assertIn("Dinilai", rendered)
        self.assertIn("Baik", rendered)
        self.assertIn("Mudah", rendered)

    def test_keyboard_interrupt_exits_cleanly(self) -> None:
        repository = MemoryRepository()
        menus = QuickdrawMenus(
            repository=repository,
            study_service=StudyService(repository),
            ai_service=object(),
        )
        output = StringIO()
        test_console = Console(file=output, width=80, force_terminal=False)

        with (
            patch.object(display, "console", test_console),
            patch(
                "src.ui.menus.Prompt.ask",
                side_effect=KeyboardInterrupt,
            ),
        ):
            menus.run()

        rendered = output.getvalue()
        self.assertIn("Dibatalkan", rendered)
        self.assertIn("Sampai jumpa!", rendered)


if __name__ == "__main__":
    unittest.main()
