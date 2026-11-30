from datetime import datetime, timezone
from pathlib import Path

from dotenv import set_key
from rich.prompt import IntPrompt, Prompt, Confirm

from src.models import Card, Deck
from src.services.ai_service import AIService, AIServiceError
from src.services.io_service import import_markdown, parse_markdown_cards
from src.services.study_service import StudyService
from src.storage import TinyDBDeckRepository
from src.ui import display
from src.utils.helpers import discover_markdown_files, parse_utc


class QuickdrawMenus:
    def __init__(
        self,
        repository: TinyDBDeckRepository,
        study_service: StudyService,
        ai_service: AIService,
    ):
        self.repository = repository
        self.study_service = study_service
        self.ai_service = ai_service

    def run(self) -> None:
        while True:
            display.show_main_menu()
            choice = Prompt.ask(
                "Pilih menu", choices=["0", "1", "2", "3", "4", "5"]
            )
            if choice == "0":
                display.console.print("Sampai jumpa!")
                return
            if choice == "1":
                self.study_menu()
            elif choice == "2":
                self.deck_menu()
            elif choice == "3":
                self.card_menu()
            elif choice == "4":
                self.import_menu()
            elif choice == "5":
                self.ai_menu()

    def deck_menu(self) -> None:
        while True:
            display.console.print(
                "\n[bold]KELOLA DEK[/bold]\n"
                "[1] Lihat semua dek\n[2] Buat dek baru\n[3] Lihat statistik\n"
                "[4] Hapus dek\n[0] Kembali"
            )
            choice = Prompt.ask("Pilih menu", choices=["0", "1", "2", "3", "4"])
            if choice == "0":
                return
            if choice == "1":
                decks = self.repository.get_all_decks()
                if decks:
                    display.show_decks(decks, self.study_service.deck_stats)
                else:
                    display.console.print("Belum ada dek.")
            elif choice == "2":
                name = Prompt.ask("Nama dek").strip()
                if not name:
                    display.console.print("[red]Nama dek tidak boleh kosong.[/red]")
                elif self.repository.get_deck_by_name(name):
                    display.console.print(
                        "[red]Dek dengan nama tersebut sudah ada.[/red]"
                    )
                else:
                    self.repository.save_deck(Deck(name=name))
                    display.console.print(f"Dek [bold]{name}[/bold] berhasil dibuat.")
            elif choice == "3":
                deck = self._choose_deck()
                if deck:
                    display.show_stats(deck, self.study_service.deck_stats(deck))
            elif choice == "4":
                deck = self._choose_deck()
                if deck and Confirm.ask(
                    f"Hapus dek {deck.name!r} beserta semua kartunya?"
                ):
                    self.repository.delete_deck(deck.id)
                    display.console.print("Dek berhasil dihapus.")

    def card_menu(self) -> None:
        while True:
            display.console.print(
                "\n[bold]KELOLA KARTU[/bold]\n"
                "[1] Tambahkan kartu\n[2] Lihat daftar kartu\n[3] Periksa kartu\n"
                "[4] Hapus kartu\n[0] Kembali"
            )
            choice = Prompt.ask("Pilih menu", choices=["0", "1", "2", "3", "4"])
            if choice == "0":
                return
            if choice == "1":
                deck = self._choose_deck()
                if deck:
                    try:
                        front = self._multiline_input("Sisi depan")
                        back = self._multiline_input("Sisi belakang")
                    except ValueError as error:
                        display.console.print(f"[red]{error}[/red]")
                        continue
                    deck.cards.append(Card(front=front, back=back))
                    self.repository.save_deck(deck)
                    display.console.print("Kartu berhasil ditambahkan.")
            elif choice == "2":
                deck = self._choose_deck()
                if deck:
                    self._browse_cards(deck)
            elif choice == "3":
                selected = self._choose_card()
                if selected:
                    display.show_card_details(selected[1])
            elif choice == "4":
                selected = self._choose_card()
                if selected:
                    deck, card = selected
                    if Confirm.ask(f"Hapus kartu dengan ID {card.id}?"):
                        deck.cards.remove(card)
                        self.repository.save_deck(deck)
                        display.console.print("Kartu berhasil dihapus.")

    def study_menu(self) -> None:
        deck = self._choose_deck()
        if deck is None:
            return
        due_cards = self.study_service.due_cards(deck)
        if not due_cards:
            display.console.print("Tidak ada kartu yang perlu dipelajari. Bagus!")
            return

        display.console.print(
            f"Sesi belajar dimulai dengan {len(due_cards)} kartu yang jatuh tempo. "
            "Setiap kartu hanya ditampilkan satu kali dalam sesi ini."
        )
        for index, card in enumerate(due_cards, start=1):
            display.show_study_card(card, index, len(due_cards))
            rating = int(
                Prompt.ask(
                    "Nilai ingatan: [1] Ulangi  [2] Sulit  [3] Baik  [4] Mudah",
                    choices=["1", "2", "3", "4"],
                )
            )
            self.study_service.review_card(deck.id, card.id, rating)
        display.console.print(
            "Sesi belajar selesai. Kemajuan disimpan setelah setiap penilaian."
        )

    def import_menu(self) -> None:
        root = Path.cwd()
        files = discover_markdown_files(root)
        if files:
            display.console.print("Berkas Markdown yang ditemukan:")
            for index, path in enumerate(files, start=1):
                display.console.print(f"[{index}] {path.relative_to(root)}")
        else:
            display.console.print(
                "Tidak ada berkas Markdown di folder saat ini."
            )
        selection = Prompt.ask("Pilih nomor berkas atau masukkan jalur khusus")
        if selection.isdigit() and 1 <= int(selection) <= len(files):
            path = files[int(selection) - 1]
        else:
            path = Path(selection).expanduser()

        deck_name = Prompt.ask("Nama dek tujuan", default=path.stem).strip()
        try:
            parsed = parse_markdown_cards(path.read_text(encoding="utf-8"))
        except (OSError, UnicodeError, ValueError) as error:
            display.console.print(f"[red]Berkas tidak dapat dibaca: {error}[/red]")
            return
        if not parsed:
            display.console.print("[yellow]Tidak ada kartu di dalam berkas itu.[/yellow]")
            return
        display.console.print(f"Ditemukan {len(parsed)} kartu.")
        preview = [Card(front=front, back=back) for front, back in parsed]
        display.preview_cards(preview, "Pratinjau impor Markdown")
        if not Confirm.ask("Impor kartu-kartu ini?"):
            display.console.print("Impor dibatalkan.")
            return
        try:
            deck, added = import_markdown(path, deck_name, self.repository)
        except (OSError, UnicodeError, ValueError) as error:
            display.console.print(f"[red]Impor gagal: {error}[/red]")
            return
        display.console.print(
            f"Berhasil mengimpor {added} kartu baru ke dek [bold]{deck.name}[/bold]; "
            f"{len(parsed) - added} kartu duplikat dilewati."
        )

    def ai_menu(self) -> None:
        api_key = self.ai_service.configured_api_key()
        if not api_key:
            api_key = Prompt.ask("Kunci API Gemini", password=True).strip()
            if not api_key:
                display.console.print("[red]Kunci API diperlukan.[/red]")
                return
            if Confirm.ask("Simpan kunci ini ke .env untuk penggunaan berikutnya?"):
                set_key(".env", "GEMINI_API_KEY", api_key)

        topic = Prompt.ask("Topik").strip()
        deck_name = Prompt.ask("Nama dek").strip()
        card_count = IntPrompt.ask("Jumlah kartu", default=10)
        try:
            with display.console.status(
                "Membuat kartu dengan Gemini (proses ini dapat memerlukan hingga 60 detik)..."
            ):
                generated_deck = self.ai_service.generate_deck(
                    topic, deck_name, card_count, api_key
                )
        except (AIServiceError, ValueError, OSError) as error:
            display.console.print(f"[red]Dek gagal dibuat: {error}[/red]")
            return

        display.preview_cards(generated_deck.cards, "Pratinjau dek dari AI")
        if not Confirm.ask("Simpan kartu-kartu ini ke dek?"):
            display.console.print("Dek dibuang; tidak ada yang disimpan.")
            return

        existing = self.repository.get_deck_by_name(generated_deck.name)
        if existing is None:
            self.repository.save_deck(generated_deck)
            saved_count = len(generated_deck.cards)
        else:
            existing_fronts = {card.front for card in existing.cards}
            new_cards = []
            for card in generated_deck.cards:
                if card.front not in existing_fronts:
                    new_cards.append(card)
                    existing_fronts.add(card.front)
            existing.cards.extend(new_cards)
            if new_cards:
                self.repository.save_deck(existing)
            saved_count = len(new_cards)
            generated_deck = existing
        display.console.print(
            f"{saved_count} kartu baru disimpan ke dek [bold]{generated_deck.name}[/bold]."
        )

    def _choose_deck(self) -> Deck | None:
        decks = self.repository.get_all_decks()
        if not decks:
            display.console.print("Belum ada dek. Buat atau impor dek terlebih dahulu.")
            return None
        for index, deck in enumerate(decks, start=1):
            display.console.print(f"[{index}] {deck.name} ({len(deck.cards)} kartu)")
        selection = int(
            Prompt.ask(
                "Pilih dek",
                choices=[str(index) for index in range(1, len(decks) + 1)],
            )
        )
        return decks[selection - 1]

    def _choose_card(self) -> tuple[Deck, Card] | None:
        deck = self._choose_deck()
        if deck is None or not deck.cards:
            display.console.print("Dek tersebut belum memiliki kartu.")
            return None
        display.show_card_table(deck.cards, deck.name)
        card_id = Prompt.ask("Masukkan ID kartu")
        card = next((item for item in deck.cards if item.id == card_id), None)
        if card is None:
            display.console.print("[red]ID kartu tidak ditemukan di dek tersebut.[/red]")
            return None
        return deck, card

    def _browse_cards(self, deck: Deck) -> None:
        page_size = 20
        page = 0
        search = ""
        due_only = False
        while True:
            now = datetime.now(timezone.utc)
            cards = [
                card
                for card in deck.cards
                if (
                    not search
                    or search.casefold() in card.front.casefold()
                    or search.casefold() in card.back.casefold()
                )
                and (not due_only or parse_utc(card.stats.next_review) <= now)
            ]
            max_page = max(0, (len(cards) - 1) // page_size)
            page = min(page, max_page)
            current = cards[page * page_size : (page + 1) * page_size]
            display.show_card_table(
                current, f"{deck.name} — halaman {page + 1}/{max_page + 1}"
            )
            command = Prompt.ask(
                "[N] Berikutnya, [P] Sebelumnya, [S] Cari, "
                "[D] Jatuh tempo saja, [A] Tampilkan semua, "
                "[V] Lihat ID, [Q] Keluar",
                default="Q",
            ).strip()
            normalized = command.casefold()
            if normalized == "q":
                return
            if normalized == "n":
                page = min(page + 1, max_page)
            elif normalized == "p":
                page = max(page - 1, 0)
            elif normalized == "s":
                search = Prompt.ask("Kata kunci pencarian", default="").strip()
                page = 0
            elif normalized == "d":
                due_only = not due_only
                page = 0
            elif normalized == "a":
                with display.console.pager(styles=True):
                    display.show_card_table(cards, f"Semua kartu — {deck.name}")
            elif normalized.startswith("v"):
                card_id = command[1:].strip() or Prompt.ask("ID kartu")
                card = next((item for item in cards if item.id == card_id), None)
                if card:
                    display.show_card_details(card)
                else:
                    display.console.print("[red]ID kartu tidak ditemukan.[/red]")

    @staticmethod
    def _multiline_input(label: str) -> str:
        display.console.print(
            f"{label} (ketik satu titik pada baris tersendiri untuk selesai):"
        )
        lines: list[str] = []
        while True:
            line = display.console.input()
            if line == ".":
                break
            lines.append(line)
        value = "\n".join(lines).strip()
        if not value:
            raise ValueError(f"{label} tidak boleh kosong.")
        return value
