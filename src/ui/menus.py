from datetime import datetime, timezone
from pathlib import Path

from dotenv import set_key
from rich.prompt import Prompt

from src.models import Card, Deck
from src.services.ai_service import AIService, AIServiceError
from src.services.io_service import import_markdown, parse_markdown_cards
from src.services.study_service import StudyService
from src.storage import TinyDBDeckRepository
from src.ui import display
from src.utils.helpers import discover_markdown_files, parse_utc


class _BackToPreviousMenu(Exception):
    pass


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
            display.show_menu(
                "KELOLA DEK",
                [
                    ("1", "Lihat semua dek"),
                    ("2", "Buat dek baru"),
                    ("3", "Lihat statistik"),
                    ("4", "Hapus dek"),
                    ("0", "Kembali"),
                ],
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
                display.show_section("BUAT DEK")
                try:
                    name = self._ask_text("Nama dek").strip()
                except _BackToPreviousMenu:
                    continue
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
                if deck is None:
                    continue
                try:
                    confirmed = self._ask_confirmation(
                        f"Hapus dek {deck.name!r} beserta semua kartunya?"
                    )
                except _BackToPreviousMenu:
                    continue
                if confirmed:
                    self.repository.delete_deck(deck.id)
                    display.console.print("Dek berhasil dihapus.")

    def card_menu(self) -> None:
        while True:
            display.show_menu(
                "KELOLA KARTU",
                [
                    ("1", "Tambahkan kartu"),
                    ("2", "Lihat daftar kartu"),
                    ("3", "Periksa kartu"),
                    ("4", "Hapus kartu"),
                    ("0", "Kembali"),
                ],
            )
            choice = Prompt.ask("Pilih menu", choices=["0", "1", "2", "3", "4"])
            if choice == "0":
                return
            if choice == "1":
                display.show_section("TAMBAH KARTU")
                try:
                    deck = self._choose_deck()
                    if deck is None:
                        continue
                    try:
                        front = self._multiline_input("Sisi depan")
                        back = self._multiline_input("Sisi belakang")
                    except ValueError as error:
                        display.console.print(f"[red]{error}[/red]")
                        continue
                except _BackToPreviousMenu:
                    display.console.print("Pengisian kartu dibatalkan.")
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
                    try:
                        confirmed = self._ask_confirmation(
                            "Hapus kartu yang dipilih?"
                        )
                    except _BackToPreviousMenu:
                        continue
                    if confirmed:
                        deck.cards.remove(card)
                        self.repository.save_deck(deck)
                        display.console.print("Kartu berhasil dihapus.")

    def study_menu(self) -> None:
        display.show_section("SESI BELAJAR")
        deck = self._choose_deck()
        if deck is None:
            return
        due_cards = self.study_service.due_cards(deck)
        if not due_cards:
            display.console.print("Tidak ada kartu yang perlu dipelajari. Bagus!")
            return

        display.show_section(
            "SESI BELAJAR",
            f"{deck.name} — {len(due_cards)} kartu jatuh tempo",
        )
        display.console.print(
            f"Sesi belajar dimulai dengan {len(due_cards)} kartu yang jatuh tempo. "
            "Setiap kartu hanya ditampilkan satu kali dalam sesi ini."
        )
        for index, card in enumerate(due_cards, start=1):
            if not display.show_study_card(card, index, len(due_cards)):
                display.console.print("Sesi belajar dibatalkan.")
                return
            rating = Prompt.ask(
                "Nilai ingatan: [1] Ulangi  [2] Sulit  [3] Baik  [4] Mudah  "
                "[0] Kembali",
                choices=["0", "1", "2", "3", "4"],
            )
            if rating == "0":
                display.console.print(
                    "Kembali ke menu sebelumnya. Kemajuan yang sudah dinilai tetap tersimpan."
                )
                return
            self.study_service.review_card(deck.id, card.id, int(rating))
        display.console.print(
            "Sesi belajar selesai. Kemajuan disimpan setelah setiap penilaian."
        )

    def import_menu(self) -> None:
        display.show_section("IMPOR DEK MARKDOWN", "Langkah 1 dari 3 — pilih berkas")
        root = Path.cwd()
        files = discover_markdown_files(root)
        if files:
            display.show_menu(
                "PILIH BERKAS MARKDOWN",
                [
                    (str(index), str(path.relative_to(root)))
                    for index, path in enumerate(files, start=1)
                ],
                subtitle="Pilih nomor atau masukkan jalur berkas lain",
            )
        else:
            display.console.print(
                "Tidak ada berkas Markdown di folder saat ini."
            )
        try:
            selection = self._ask_text(
                "Pilih nomor berkas atau masukkan jalur khusus"
            )
        except _BackToPreviousMenu:
            display.console.print("Impor dibatalkan.")
            return
        if selection.isdigit() and 1 <= int(selection) <= len(files):
            path = files[int(selection) - 1]
        else:
            path = Path(selection).expanduser()

        display.show_section("IMPOR DEK MARKDOWN", "Langkah 2 dari 3 — tentukan dek")
        try:
            deck_name = self._ask_text(
                "Nama dek tujuan",
                default=path.stem,
            ).strip()
        except _BackToPreviousMenu:
            display.console.print("Impor dibatalkan.")
            return
        if not deck_name:
            display.console.print("[red]Nama dek tidak boleh kosong.[/red]")
            return
        try:
            parsed = parse_markdown_cards(path.read_text(encoding="utf-8"))
        except (OSError, UnicodeError, ValueError) as error:
            display.console.print(f"[red]Berkas tidak dapat dibaca: {error}[/red]")
            return
        if not parsed:
            display.console.print(
                "[yellow]Tidak ada kartu di dalam berkas itu.[/yellow]"
            )
            return
        existing_deck = self.repository.get_deck_by_name(deck_name)
        seen_fronts = (
            {card.front for card in existing_deck.cards}
            if existing_deck is not None
            else set()
        )
        new_cards: list[Card] = []
        duplicate_count = 0
        for front, back in parsed:
            if front in seen_fronts:
                duplicate_count += 1
            else:
                new_cards.append(Card(front=front, back=back))
                seen_fronts.add(front)

        if not new_cards:
            display.console.print(
                f"Semua {len(parsed)} kartu sudah ada di dek [bold]{deck_name}[/bold]. "
                "Tidak ada perubahan."
            )
            return

        display.show_section(
            "IMPOR DEK MARKDOWN", "Langkah 3 dari 3 — tinjau dan konfirmasi"
        )
        preview_limit = 5
        display.console.print(
            f"Total: {len(parsed)} | Kartu baru: {len(new_cards)} | "
            f"Duplikat dilewati: {duplicate_count}"
        )
        display.preview_cards(
            new_cards[:preview_limit],
            f"Pratinjau {min(len(new_cards), preview_limit)} kartu baru",
        )
        if len(new_cards) > preview_limit:
            display.console.print(
                f"[dim]... dan {len(new_cards) - preview_limit} kartu baru lainnya "
                "tidak ditampilkan.[/dim]"
            )
        try:
            confirmed = self._ask_confirmation(
                f"Impor {len(new_cards)} kartu baru ke dek ini?"
            )
        except _BackToPreviousMenu:
            display.console.print("Impor dibatalkan.")
            return
        if not confirmed:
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
        try:
            self._run_ai_menu()
        except _BackToPreviousMenu:
            display.console.print("Kembali ke menu utama.")

    def _run_ai_menu(self) -> None:
        display.show_section(
            "BUAT DEK DENGAN AI", "Langkah 1 — siapkan topik dan jumlah kartu"
        )
        api_key = self.ai_service.configured_api_key()
        if not api_key:
            api_key = self._ask_text(
                "Kunci API Gemini",
                password=True,
            ).strip()
            if not api_key:
                display.console.print("[red]Kunci API diperlukan.[/red]")
                return
            if self._ask_confirmation(
                "Simpan kunci ini ke .env untuk penggunaan berikutnya?"
            ):
                set_key(".env", "GEMINI_API_KEY", api_key)

        topic = ""
        while not topic:
            topic = self._ask_text("Topik").strip()
            if not topic:
                display.console.print("[red]Topik tidak boleh kosong.[/red]")
        deck_name = ""
        while not deck_name:
            deck_name = self._ask_text("Nama dek").strip()
            if not deck_name:
                display.console.print("[red]Nama dek tidak boleh kosong.[/red]")
        while True:
            raw_card_count = self._ask_text(
                "Jumlah kartu (5–30; 0 untuk kembali)",
                default="10",
            ).strip()
            try:
                card_count = int(raw_card_count)
            except ValueError:
                display.console.print("[red]Masukkan jumlah kartu berupa angka.[/red]")
                continue
            if card_count == 0:
                raise _BackToPreviousMenu
            if 5 <= card_count <= 30:
                break
            display.console.print("[red]Jumlah kartu harus antara 5 dan 30.[/red]")

        while True:
            try:
                with display.console.status(
                    "Membuat kartu dengan Gemini (proses ini dapat memerlukan hingga 60 detik)..."
                ):
                    generated_deck = self.ai_service.generate_deck(
                        topic, deck_name, card_count, api_key
                    )
                break
            except (AIServiceError, ValueError, OSError) as error:
                display.console.print(f"[red]Dek gagal dibuat: {error}[/red]")
                retry = Prompt.ask(
                    "Ketik [C] untuk mencoba lagi dengan isian yang sama "
                    "atau [K] untuk kembali",
                    choices=["c", "k"],
                    case_sensitive=False,
                )
                if retry.casefold() != "c":
                    return

        display.show_section(
            "BUAT DEK DENGAN AI", "Langkah 2 — tinjau kartu sebelum disimpan"
        )
        display.preview_cards(generated_deck.cards, "Pratinjau dek dari AI")
        if not self._ask_confirmation("Simpan kartu-kartu ini ke dek?"):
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

    @staticmethod
    def _ask_text(
        label: str,
        *,
        default: str | None = None,
        password: bool = False,
    ) -> str:
        prompt = (
            f"{label} (ketik :kembali untuk kembali; "
            r"\:kembali untuk memasukkan teks literal)"
        )
        response = Prompt.ask(
            prompt,
            default=default,
            password=password,
        )
        normalized = response.strip().casefold()
        if normalized == r"\:kembali":
            return response.strip()[1:]
        if normalized == ":kembali":
            raise _BackToPreviousMenu
        return response

    @staticmethod
    def _ask_confirmation(prompt: str) -> bool:
        choice = Prompt.ask(
            f"{prompt} [Y] Ya, [N] Tidak, [B] Kembali",
            choices=["y", "n", "b"],
            case_sensitive=False,
        )
        if choice.casefold() == "b":
            raise _BackToPreviousMenu
        return choice.casefold() == "y"

    def _choose_deck(self) -> Deck | None:
        decks = self.repository.get_all_decks()
        if not decks:
            display.console.print("Belum ada dek. Buat atau impor dek terlebih dahulu.")
            return None
        display.show_menu(
            "PILIH DEK",
            [
                ("0", "Kembali"),
                *[
                    (str(index), f"{deck.name} ({len(deck.cards)} kartu)")
                    for index, deck in enumerate(decks, start=1)
                ],
            ],
        )
        selection = int(
            Prompt.ask(
                "Pilih dek (0 untuk kembali)",
                choices=[
                    "0",
                    *[str(index) for index in range(1, len(decks) + 1)],
                ],
            )
        )
        if selection == 0:
            return None
        return decks[selection - 1]

    def _choose_card(self) -> tuple[Deck, Card] | None:
        deck = self._choose_deck()
        if deck is None:
            return None
        if not deck.cards:
            display.console.print("Dek tersebut belum memiliki kartu.")
            return None
        card = self._browse_cards(deck, selecting=True)
        return (deck, card) if card is not None else None

    def _browse_cards(self, deck: Deck, selecting: bool = False) -> Card | None:
        page_size = 20
        page = 0
        search = ""
        due_only = False
        display.show_section(
            "PILIH KARTU" if selecting else "DAFTAR KARTU",
            deck.name,
        )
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
            display.console.print(
                f"[dim]Hasil: {len(cards)} kartu | "
                f"Halaman {page + 1}/{max_page + 1}[/dim]"
            )
            if search or due_only:
                active_filters = []
                if search:
                    active_filters.append(f'pencarian: "{search}"')
                if due_only:
                    active_filters.append("hanya kartu jatuh tempo")
                display.console.print(
                    f"[dim]Filter aktif: {'; '.join(active_filters)}[/dim]"
                )
            if not cards:
                display.console.print(
                    "[yellow]Tidak ada kartu yang cocok. Gunakan \\[S] untuk "
                    "mengubah/menghapus pencarian, \\[D] untuk mengubah filter, "
                    "atau \\[Q] untuk kembali.[/yellow]"
                )
            else:
                display.show_card_table(
                    current,
                    f"{deck.name} — halaman {page + 1}/{max_page + 1} "
                    f"({len(cards)} hasil)",
                )
            number_hint = (
                "Pilih nomor kartu"
                if selecting
                else "Ketik nomor kartu untuk melihat detail"
            )
            quit_hint = "[Q/0] Batal" if selecting else "[Q/0] Kembali"
            command = Prompt.ask(
                f"{number_hint} | [N] Berikutnya, [P] Sebelumnya, [S] Cari, "
                f"[D] Jatuh tempo saja, {quit_hint}",
                default="Q",
            ).strip()
            normalized = command.casefold()
            if normalized in {"q", "0"}:
                return None
            if normalized.isdigit():
                selection = int(normalized)
                if 1 <= selection <= len(current):
                    selected_card = current[selection - 1]
                    if selecting:
                        return selected_card
                    display.show_card_details(selected_card)
                elif not current:
                    display.console.print(
                        "[red]Tidak ada kartu yang dapat dipilih. Ubah pencarian "
                        "atau filter terlebih dahulu.[/red]"
                    )
                else:
                    display.console.print(
                        f"[red]Nomor kartu harus antara 1 dan {len(current)}.[/red]"
                    )
                continue
            if normalized == "n":
                page = min(page + 1, max_page)
            elif normalized == "p":
                page = max(page - 1, 0)
            elif normalized == "s":
                try:
                    search = self._ask_text(
                        "Kata kunci (kosongkan untuk menghapus pencarian)",
                        default="",
                    ).strip()
                except _BackToPreviousMenu:
                    return None
                page = 0
            elif normalized == "d":
                due_only = not due_only
                page = 0
            else:
                display.console.print(
                    "[red]Perintah tidak dikenali. Ikuti pilihan yang ditampilkan.[/red]"
                )

    @staticmethod
    def _multiline_input(label: str) -> str:
        display.console.print(
            f"{label} (ketik :selesai pada baris tersendiri untuk selesai, "
            r":kembali untuk membatalkan; awali dengan \ untuk menyimpan token):"
        )
        lines: list[str] = []
        while True:
            line = display.console.input()
            if line == ":selesai":
                break
            if line == ":kembali":
                raise _BackToPreviousMenu
            if line in {r"\:selesai", r"\:kembali"}:
                line = line[1:]
            lines.append(line)
        value = "\n".join(lines).strip()
        if not value:
            raise ValueError(f"{label} tidak boleh kosong.")
        return value
