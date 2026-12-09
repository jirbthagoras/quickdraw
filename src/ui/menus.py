from datetime import datetime, timezone
from pathlib import Path

from dotenv import set_key
from rich.prompt import Prompt
from rich.table import Table
from rich.text import Text

from src.models import Card, Deck
from src.services.ai_service import AIService, AIServiceError
from src.services.application_service import QuickdrawActions
from src.services.study_service import StudyService
from src.storage import TinyDBDeckRepository
from src.ui import display
from src.utils.helpers import discover_markdown_files, parse_utc


class _BackToPreviousMenu(Exception):
    pass


class _CliPrompt(Prompt):
    validate_error_message = "[prompt.invalid]Masukkan nilai yang valid."
    illegal_choice_message = (
        "[prompt.invalid.choice]Pilih salah satu opsi yang tersedia."
    )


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
        self.actions = QuickdrawActions(repository, study_service, ai_service)

    def run(self) -> None:
        try:
            self._main_menu()
        except (KeyboardInterrupt, EOFError):
            display.console.print()
            display.print_notice("Dibatalkan.", "warning")
        finally:
            display.console.print("Sampai jumpa!")

    def _main_menu(self) -> None:
        notice: Text | None = None
        while True:
            display.show_main_menu(status=self._status(), notice=notice)
            notice = None
            choice = self._ask_choice(
                "Pilih menu", ["0", "1", "2", "3", "4", "5", "q", "?"]
            )
            if choice in {"0", "q"}:
                return
            if choice == "?":
                self._show_help()
            elif choice == "1":
                self.study_menu()
            elif choice == "2":
                self.deck_menu()
            elif choice == "3":
                self.card_menu()
            elif choice == "4":
                self.import_menu()
            elif choice == "5":
                self.ai_menu()

    def _status(self) -> str:
        decks = self.repository.get_all_decks()
        due = sum(
            self.study_service.deck_stats(deck).due_today for deck in decks
        )
        if display.console.width < 72:
            return f"{len(decks)} dek · {due} jatuh"
        total_cards = sum(len(deck.cards) for deck in decks)
        return f"{len(decks)} dek · {total_cards} kartu · {due} jatuh tempo"

    def deck_menu(self) -> None:
        notice: Text | None = None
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
                status=self._status(),
                notice=notice,
                hints="0 Kembali · ? Bantuan",
            )
            notice = None
            choice = self._ask_choice(
                "Pilih", ["0", "1", "2", "3", "4", "q", "?"]
            )
            if choice in {"0", "q"}:
                return
            if choice == "?":
                self._show_help()
                continue
            if choice == "1":
                decks = self.repository.get_all_decks()
                if decks:
                    display.begin_screen("DAFTAR DEK", self._status())
                    display.show_decks(decks, self.study_service.deck_stats)
                    display.pause()
                else:
                    notice = display.notice_text("Belum ada dek.", "warning")
            elif choice == "2":
                display.begin_screen("BUAT DEK", self._status())
                try:
                    name = self._ask_text("Nama dek").strip()
                except _BackToPreviousMenu:
                    continue
                try:
                    deck = self.actions.create_deck(name)
                except ValueError as error:
                    notice = display.notice_text(str(error), "error")
                else:
                    notice = display.notice_text(
                        f"Dek {deck.name} berhasil dibuat.", "success"
                    )
            elif choice == "3":
                deck = self._choose_deck()
                if deck:
                    display.begin_screen(
                        f"STATISTIK · {deck.name}", self._status()
                    )
                    display.show_stats(
                        deck, self.study_service.deck_stats(deck)
                    )
                    display.pause()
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
                    self.actions.delete_deck(deck.id)
                    notice = display.notice_text(
                        "Dek berhasil dihapus.", "success"
                    )

    def card_menu(self) -> None:
        notice: Text | None = None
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
                status=self._status(),
                notice=notice,
                hints="0 Kembali · ? Bantuan",
            )
            notice = None
            choice = self._ask_choice(
                "Pilih", ["0", "1", "2", "3", "4", "q", "?"]
            )
            if choice in {"0", "q"}:
                return
            if choice == "?":
                self._show_help()
                continue
            if choice == "1":
                try:
                    deck = self._choose_deck()
                    if deck is None:
                        continue
                    display.begin_screen(
                        f"TAMBAH KARTU · {deck.name}", self._status()
                    )
                    display.end_screen(
                        "Sisi depan · :selesai selesai · :kembali batal"
                    )
                    front = self._multiline_input("Sisi depan")
                    display.end_screen(
                        "Sisi belakang · :selesai selesai · :kembali batal"
                    )
                    back = self._multiline_input("Sisi belakang")
                except _BackToPreviousMenu:
                    notice = display.notice_text(
                        "Pengisian kartu dibatalkan.", "warning"
                    )
                    continue
                except ValueError as error:
                    notice = display.notice_text(str(error), "error")
                    continue
                self.actions.add_card(deck.id, front, back)
                notice = display.notice_text(
                    "Kartu berhasil ditambahkan.", "success"
                )
            elif choice == "2":
                deck = self._choose_deck()
                if deck:
                    self._browse_cards(deck)
            elif choice == "3":
                selected = self._choose_card()
                if selected:
                    deck, card = selected
                    display.begin_screen(
                        f"DETAIL KARTU · {deck.name}", self._status()
                    )
                    display.show_card_details(card)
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
                        self.actions.delete_card(deck.id, card.id)
                        notice = display.notice_text(
                            "Kartu berhasil dihapus.", "success"
                        )

    def study_menu(self) -> None:
        deck = self._choose_deck()
        if deck is None:
            return
        due_cards = self.actions.due_cards(deck)
        if not due_cards:
            display.begin_screen(
                f"SESI BELAJAR · {deck.name}", self._status()
            )
            display.print_notice(
                "Tidak ada kartu yang jatuh tempo. Bagus!", "success"
            )
            display.pause()
            return

        counts = {1: 0, 2: 0, 3: 0, 4: 0}
        reviewed = 0
        for index, card in enumerate(due_cards, start=1):
            display.begin_screen(
                f"SESI BELAJAR · {deck.name}", self._status()
            )
            if not display.show_study_card(card, index, len(due_cards)):
                break
            display.end_screen(
                "1 Ulangi · 2 Sulit · 3 Baik · 4 Mudah · 0 Selesai"
            )
            rating = self._ask_choice("Nilai", ["0", "1", "2", "3", "4"])
            if rating == "0":
                break
            self.actions.review_card(deck.id, card.id, int(rating))
            counts[int(rating)] += 1
            reviewed += 1

        fresh_deck = self.repository.get_deck_by_id(deck.id)
        remaining = (
            len(self.actions.due_cards(fresh_deck)) if fresh_deck else 0
        )
        display.begin_screen(f"SESI BELAJAR · {deck.name}", self._status())
        if reviewed:
            display.show_study_summary(deck.name, counts, remaining)
        else:
            display.print_notice(
                "Sesi dihentikan. Tidak ada penilaian yang disimpan.",
                "warning",
            )
        display.pause()

    def import_menu(self) -> None:
        root = Path.cwd()
        files = discover_markdown_files(root)
        if files:
            display.show_menu(
                "IMPOR DEK MARKDOWN · 1/3",
                [
                    (str(index), str(path.relative_to(root)))
                    for index, path in enumerate(files, start=1)
                ],
                subtitle="Pilih berkas markdown",
                status=self._status(),
                hints="Nomor atau jalur · :kembali batal",
            )
        else:
            display.begin_screen("IMPOR DEK MARKDOWN · 1/3", self._status())
            display.print_notice(
                "Tidak ada berkas Markdown di folder saat ini.", "warning"
            )
            display.end_screen("Jalur berkas · :kembali batal")
        try:
            selection = self._ask_text("Berkas").strip()
        except _BackToPreviousMenu:
            display.print_notice("Impor dibatalkan.", "warning")
            return
        if selection.isdigit() and 1 <= int(selection) <= len(files):
            path = files[int(selection) - 1]
        else:
            path = Path(selection).expanduser()

        display.begin_screen("IMPOR DEK MARKDOWN · 2/3", self._status())
        display.console.print(Text("Tentukan nama dek", style="bold"))
        display.end_screen("Enter memakai nama berkas · :kembali batal")
        try:
            deck_name = self._ask_text(
                "Nama dek",
                default=path.stem,
            ).strip()
        except _BackToPreviousMenu:
            display.print_notice("Impor dibatalkan.", "warning")
            return
        if not deck_name:
            display.print_notice("Nama dek tidak boleh kosong.", "error")
            return
        try:
            content = path.read_text(encoding="utf-8")
            preview = self.actions.preview_markdown_import(content, deck_name)
        except (OSError, UnicodeError, ValueError) as error:
            display.print_notice(
                f"Berkas tidak dapat dibaca: {error}", "error"
            )
            return
        if not preview.total_cards:
            display.print_notice(
                "Tidak ada kartu di dalam berkas itu.", "warning"
            )
            return

        if not preview.new_cards:
            display.print_notice(
                f"Semua {preview.total_cards} kartu sudah ada di dek "
                f"{deck_name}. Tidak ada perubahan.",
                "info",
            )
            display.pause()
            return

        display.begin_screen("IMPOR DEK MARKDOWN · 3/3", self._status())
        preview_limit = 5
        display.console.print(
            Text(
                f"Total: {preview.total_cards} · "
                f"Kartu baru: {len(preview.new_cards)} · "
                f"Duplikat dilewati: {preview.duplicate_count}",
                style="dim",
            )
        )
        display.preview_cards(
            preview.new_cards[:preview_limit],
            f"Pratinjau {min(len(preview.new_cards), preview_limit)} kartu baru",
        )
        if len(preview.new_cards) > preview_limit:
            display.console.print(
                Text(
                    f"... dan {len(preview.new_cards) - preview_limit} "
                    "kartu baru lainnya tidak ditampilkan.",
                    style="dim",
                )
            )
        display.end_screen("y Simpan · n Batal · 0 Kembali")
        try:
            confirmed = self._ask_confirmation(
                f"Impor {len(preview.new_cards)} kartu baru ke dek ini?"
            )
        except _BackToPreviousMenu:
            display.print_notice("Impor dibatalkan.", "warning")
            return
        if not confirmed:
            display.print_notice("Impor dibatalkan.", "warning")
            return
        try:
            deck, added = self.actions.import_markdown_content(
                content, deck_name
            )
        except ValueError as error:
            display.print_notice(f"Impor gagal: {error}", "error")
            return
        display.print_notice(
            f"Berhasil mengimpor {added} kartu baru ke dek {deck.name}; "
            f"{preview.total_cards - added} kartu duplikat dilewati.",
            "success",
        )
        display.pause()

    def ai_menu(self) -> None:
        try:
            self._run_ai_menu()
        except _BackToPreviousMenu:
            display.print_notice("Kembali ke menu utama.", "info")

    def _run_ai_menu(self) -> None:
        display.begin_screen("BUAT DEK DENGAN AI · 1/2", self._status())
        display.console.print(
            Text("Siapkan topik dan jumlah kartu", style="bold")
        )
        api_key = self.ai_service.configured_api_key()
        if not api_key:
            display.end_screen("Kunci API Gemini · :kembali batal")
            api_key = self._ask_text(
                "Kunci API Gemini",
                password=True,
            ).strip()
            if not api_key:
                display.print_notice("Kunci API diperlukan.", "error")
                return
            if self._ask_confirmation(
                "Simpan kunci ini ke .env untuk penggunaan berikutnya?"
            ):
                try:
                    set_key(".env", "GEMINI_API_KEY", api_key)
                except OSError as error:
                    display.print_notice(
                        f"Gagal menyimpan kunci: {error}", "warning"
                    )

        topic = ""
        while not topic:
            display.end_screen("Topik · :kembali batal")
            topic = self._ask_text("Topik").strip()
            if not topic:
                display.print_notice("Topik tidak boleh kosong.", "error")
        deck_name = ""
        while not deck_name:
            display.end_screen("Nama dek · :kembali batal")
            deck_name = self._ask_text("Nama dek").strip()
            if not deck_name:
                display.print_notice("Nama dek tidak boleh kosong.", "error")
        while True:
            display.end_screen("5–30 kartu · 0 kembali")
            raw_card_count = self._ask_text(
                "Jumlah kartu",
                default="10",
            ).strip()
            try:
                card_count = int(raw_card_count)
            except ValueError:
                display.print_notice(
                    "Masukkan jumlah kartu berupa angka.", "error"
                )
                continue
            if card_count == 0:
                raise _BackToPreviousMenu
            if 5 <= card_count <= 30:
                break
            display.print_notice(
                "Jumlah kartu harus antara 5 dan 30.", "error"
            )

        while True:
            try:
                with display.console.status(
                    "Membuat kartu… (maks. 60 detik)"
                ):
                    generated_deck = self.actions.generate_deck(
                        topic, deck_name, card_count, api_key
                    )
                break
            except (AIServiceError, ValueError, OSError) as error:
                display.print_notice(f"Dek gagal dibuat: {error}", "error")
                display.end_screen("c Coba lagi · k Kembali")
                retry = self._ask_choice("Pilih", ["c", "k"])
                if retry.casefold() != "c":
                    return

        display.begin_screen("BUAT DEK DENGAN AI · 2/2", self._status())
        display.console.print(
            Text("Tinjau kartu sebelum disimpan", style="bold")
        )
        display.preview_cards(generated_deck.cards, "Pratinjau dek dari AI")
        display.end_screen("y Simpan · n Buang · 0 Kembali")
        if not self._ask_confirmation("Simpan kartu-kartu ini ke dek?"):
            display.print_notice(
                "Dek dibuang; tidak ada yang disimpan.", "warning"
            )
            display.pause()
            return

        generated_deck, saved_count = self.actions.save_generated_deck(
            generated_deck
        )
        display.print_notice(
            f"{saved_count} kartu baru disimpan ke dek {generated_deck.name}.",
            "success",
        )
        display.pause()

    def _show_help(self) -> None:
        display.begin_screen("BANTUAN", self._status())
        table = Table.grid(padding=(0, 2))
        table.add_column(style="bold cyan", no_wrap=True)
        table.add_column()
        rows = (
            ("0 / q", "Kembali; di menu utama untuk keluar"),
            ("Enter", "Memakai nilai default bila tersedia"),
            ("?", "Membuka bantuan"),
            (":kembali / :b", "Membatalkan input teks"),
            ("\\:kembali / \\:b", "Memasukkan teks tersebut secara literal"),
            (":selesai", "Menyelesaikan input multiline"),
        )
        for key, description in rows:
            table.add_row(key, description)
        display.console.print(table)
        display.pause()

    def _show_browse_help(self) -> None:
        display.begin_screen("BANTUAN DAFTAR KARTU", self._status())
        table = Table.grid(padding=(0, 2))
        table.add_column(style="bold cyan", no_wrap=True)
        table.add_column()
        rows = (
            ("1–9", "Buka detail atau pilih kartu pada halaman ini"),
            ("n / p", "Halaman berikutnya / sebelumnya"),
            ("s", "Cari (kosongkan untuk menghapus pencarian)"),
            ("d", "Nyalakan atau matikan filter jatuh tempo"),
            ("0 / q", "Kembali"),
        )
        for key, description in rows:
            table.add_row(key, description)
        display.console.print(table)
        display.pause()

    @staticmethod
    def _ask_choice(
        prompt: str,
        choices: list[str],
        *,
        default: str | None = None,
    ) -> str:
        if default is None:
            return _CliPrompt.ask(
                prompt,
                choices=choices,
                show_choices=False,
                case_sensitive=False,
            )
        return _CliPrompt.ask(
            prompt,
            choices=choices,
            show_choices=False,
            case_sensitive=False,
            default=default,
        )

    @staticmethod
    def _ask_text(
        label: str,
        *,
        default: str | None = None,
        password: bool = False,
    ) -> str:
        if default is None:
            response = _CliPrompt.ask(label, password=password)
        else:
            response = _CliPrompt.ask(
                label,
                default=default,
                password=password,
                show_default=bool(default),
            )
        normalized = response.strip().casefold()
        if normalized in {r"\:kembali", r"\:b"}:
            return response.strip()[1:]
        if normalized in {":kembali", ":b"}:
            raise _BackToPreviousMenu
        return response

    @staticmethod
    def _ask_confirmation(prompt: str) -> bool:
        choice = _CliPrompt.ask(
            f"{prompt} (y=Ya · n=Tidak · 0=Kembali)",
            choices=["y", "n", "0", "q"],
            case_sensitive=False,
            show_choices=False,
        )
        if choice.casefold() in {"0", "q"}:
            raise _BackToPreviousMenu
        return choice.casefold() == "y"

    def _choose_deck(self) -> Deck | None:
        decks = self.repository.get_all_decks()
        if not decks:
            display.print_notice(
                "Belum ada dek. Buat atau impor dek terlebih dahulu.",
                "warning",
            )
            display.pause()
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
            subtitle="Pilih dek tujuan",
            status=self._status(),
            hints="0 Kembali · q Batal",
        )
        selection = self._ask_choice(
            "Pilih dek",
            ["0", "q", *[str(index) for index in range(1, len(decks) + 1)]],
        )
        if selection in {"0", "q"}:
            return None
        return decks[int(selection) - 1]

    def _choose_card(self) -> tuple[Deck, Card] | None:
        deck = self._choose_deck()
        if deck is None:
            return None
        if not deck.cards:
            display.print_notice(
                "Dek tersebut belum memiliki kartu.", "warning"
            )
            display.pause()
            return None
        card = self._browse_cards(deck, selecting=True)
        return (deck, card) if card is not None else None

    def _browse_cards(self, deck: Deck, selecting: bool = False) -> Card | None:
        page_size = 20
        page = 0
        search = ""
        due_only = False
        notice: Text | None = None
        title = "PILIH KARTU" if selecting else "DAFTAR KARTU"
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

            display.begin_screen(title, self._status(), notice)
            notice = None
            display.console.print(Text(deck.name, style="dim"))
            display.console.print(
                Text(
                    f"Hasil: {len(cards)} kartu · "
                    f"Halaman {page + 1}/{max_page + 1}",
                    style="dim",
                )
            )
            if search or due_only:
                active_filters = []
                if search:
                    active_filters.append(f'pencarian: "{search}"')
                if due_only:
                    active_filters.append("hanya kartu jatuh tempo")
                display.console.print(
                    Text(
                        f"Filter aktif: {'; '.join(active_filters)}",
                        style="dim",
                    )
                )
            if not cards:
                display.print_notice(
                    "Tidak ada kartu yang cocok. Tekan ? untuk bantuan.",
                    "warning",
                )
            else:
                display.show_card_table(
                    current,
                    f"{deck.name} — halaman {page + 1}/{max_page + 1} "
                    f"({len(cards)} hasil)",
                )
            quit_label = "0 Batal" if selecting else "q Kembali"
            display.end_screen(
                f"n/p · s cari · d jatuh · ? bantuan · {quit_label}"
            )
            command = self._ask_choice(
                "Aksi",
                [
                    "n",
                    "p",
                    "s",
                    "d",
                    "?",
                    "0",
                    "q",
                    *[str(index) for index in range(1, len(current) + 1)],
                ],
                default="q",
            ).strip().casefold()
            if command in {"q", "0"}:
                return None
            if command == "?":
                self._show_browse_help()
                continue
            if command.isdigit():
                index = int(command)
                if not 1 <= index <= len(current):
                    notice = display.notice_text(
                        f"Nomor kartu harus antara 1 dan {len(current)}.",
                        "error",
                    )
                    continue
                selected_card = current[index - 1]
                if selecting:
                    return selected_card
                display.show_card_details(selected_card)
                continue
            if command == "n":
                page = min(page + 1, max_page)
            elif command == "p":
                page = max(page - 1, 0)
            elif command == "s":
                display.end_screen(
                    "Enter kosong menghapus pencarian · :kembali batal"
                )
                try:
                    search = self._ask_text(
                        "Kata kunci",
                        default="",
                    ).strip()
                except _BackToPreviousMenu:
                    notice = display.notice_text(
                        "Pencarian dibatalkan.", "warning"
                    )
                    continue
                page = 0
            elif command == "d":
                due_only = not due_only
                page = 0
            else:
                notice = display.notice_text(
                    "Perintah tidak dikenali. Tekan ? untuk bantuan.",
                    "error",
                )

    @staticmethod
    def _multiline_input(label: str) -> str:
        lines: list[str] = []
        while True:
            try:
                line = display.console.input()
            except EOFError as error:
                raise _BackToPreviousMenu from error
            if line == ":selesai":
                break
            if line in {":kembali", ":b"}:
                raise _BackToPreviousMenu
            if line in {r"\:selesai", r"\:kembali", r"\:b"}:
                line = line[1:]
            lines.append(line)
        value = "\n".join(lines).strip()
        if not value:
            raise ValueError(f"{label} tidak boleh kosong.")
        return value
