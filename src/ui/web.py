from datetime import datetime, timezone
from pathlib import Path

from dotenv import set_key
from nicegui import run, ui
from nicegui.events import UploadEventArguments

from src.models import Card
from src.services.ai_service import AIService, AIServiceError
from src.services.application_service import QuickdrawActions
from src.utils.helpers import parse_utc

_PAGE_SIZE = 20
_PREVIEW_LIMIT = 5
_MAX_MARKDOWN_SIZE = 2 * 1024 * 1024


def build_ui(actions: QuickdrawActions, ai_service: AIService) -> None:
    ui.colors(primary="#5b5bd6", secondary="#16a394", accent="#f2a541")
    ui.page_title("Quickdraw")
    ui.query("body").classes("bg-slate-50")

    with ui.header().classes("items-center justify-between bg-indigo-700 px-6"):
        with ui.row().classes("items-center gap-3"):
            ui.icon("style", size="md")
            ui.label("Quickdraw").classes("text-2xl font-bold")
        ui.label("Belajar • Ulangi • Kuasai").classes("text-sm opacity-90")

    ui.label(
        "Kartu belajar yang tersimpan di perangkat ini."
    ).classes("mx-auto mt-5 w-full max-w-6xl px-4 text-slate-600")

    with ui.tabs().classes("mx-auto mt-4 w-full max-w-6xl") as tabs:
        deck_tab = ui.tab("Dek")
        card_tab = ui.tab("Kartu")
        study_tab = ui.tab("Belajar")
        import_tab = ui.tab("Impor")
        ai_tab = ui.tab("Buat dengan AI")

    study_selector = None
    card_list = None
    deck_list = None
    deck_summary = None
    study_content = None
    import_preview = None
    ai_preview = None

    def notify_error(error: Exception) -> None:
        ui.notify(str(error), type="negative")

    def ask_confirmation(message: str, action) -> None:
        with ui.dialog() as dialog, ui.card().classes("min-w-80"):
            ui.label(message).classes("text-lg")
            with ui.row().classes("justify-end"):
                ui.button("Kembali", on_click=dialog.close).props("flat")

                def confirm() -> None:
                    dialog.close()
                    action()

                ui.button("Ya, lanjutkan", on_click=confirm).props("color=negative")
        dialog.open()

    def show_card_details(card: Card) -> None:
        with ui.dialog() as dialog, ui.card().classes("w-full max-w-3xl"):
            ui.markdown("### Sisi depan\n\n" + card.front)
            ui.separator()
            ui.markdown("### Sisi belakang\n\n" + card.back)
            ui.label(
                f"Pengulangan: {card.stats.repetitions} · "
                f"Interval: {card.stats.interval_days} hari · "
                f"Faktor kemudahan: {card.stats.ease_factor:.2f} · "
                f"Jumlah lupa: {card.stats.lapses}"
            ).classes("text-sm text-slate-500")
            ui.button("Tutup", on_click=dialog.close).props("flat")
        dialog.open()

    with ui.tab_panels(tabs, value=deck_tab).classes(
        "mx-auto w-full max-w-6xl px-4 pb-12"
    ):
        with ui.tab_panel(deck_tab):
            with ui.row().classes("w-full items-center justify-between"):
                with ui.column().classes("gap-0"):
                    ui.label("Dek belajar").classes("text-2xl font-semibold")
                    ui.label("Ringkasan kemajuan dan statistik semua dek.").classes(
                        "text-slate-600"
                    )
            deck_summary = ui.row().classes("w-full flex-wrap")
            with ui.card().classes("w-full"):
                with ui.row().classes("w-full items-end"):
                    deck_name_input = ui.input(
                        "Nama dek",
                        placeholder="Contoh: Biologi kelas 11",
                    ).classes("min-w-64 flex-grow")
                    deck_create_button = ui.button("Buat dek", icon="add")
            deck_list = ui.column().classes("w-full")

        with ui.tab_panel(card_tab):
            ui.label("Kelola kartu").classes("text-2xl font-semibold")
            with ui.card().classes("w-full"):
                ui.label("Tambahkan kartu").classes("text-lg font-medium")
                add_deck_select = ui.select(
                    {},
                    label="Dek tujuan",
                ).classes("w-full")
                card_front_input = ui.textarea(
                    "Sisi depan",
                    placeholder="Pertanyaan atau petunjuk",
                ).classes("w-full")
                card_back_input = ui.textarea(
                    "Sisi belakang",
                    placeholder="Jawaban atau penjelasan",
                ).classes("w-full")
                ui.button(
                    "Tambahkan kartu",
                    icon="add",
                    on_click=lambda: add_card(),
                )
            with ui.row().classes("w-full items-end"):
                card_deck_select = ui.select(
                    {},
                    label="Pilih dek untuk ditampilkan",
                ).classes("min-w-64 flex-grow")
                card_search = ui.input(
                    "Cari kartu",
                    placeholder="Cari di sisi depan atau belakang",
                ).classes("min-w-64 flex-grow")
                due_only = ui.switch("Jatuh tempo saja")
            card_list = ui.column().classes("w-full")

        with ui.tab_panel(study_tab):
            ui.label("Sesi belajar").classes("text-2xl font-semibold")
            study_selector = ui.select(
                {},
                label="Pilih dek",
            ).classes("w-full")
            study_content = ui.column().classes("w-full")

        with ui.tab_panel(import_tab):
            ui.label("Impor dek Markdown").classes("text-2xl font-semibold")
            ui.label(
                "Pilih berkas .md untuk melihat kartu baru dan duplikat sebelum impor."
            ).classes("text-slate-600")
            import_deck_name = ui.input(
                "Nama dek tujuan",
                placeholder="Nama dek",
            ).classes("w-full")
            import_state: dict[str, str] = {"content": "", "filename": ""}
            import_preview = ui.column().classes("w-full")

            async def handle_upload(event: UploadEventArguments) -> None:
                filename = Path(event.file.name).name
                if Path(filename).suffix.casefold() != ".md":
                    ui.notify("Pilih berkas dengan ekstensi .md.", type="negative")
                    return
                if event.file.size() > _MAX_MARKDOWN_SIZE:
                    ui.notify("Berkas Markdown maksimal 2 MB.", type="negative")
                    return
                try:
                    content = await event.file.text(encoding="utf-8-sig")
                except UnicodeDecodeError:
                    ui.notify("Berkas harus menggunakan UTF-8.", type="negative")
                    return
                import_state["content"] = content
                import_state["filename"] = filename
                if not import_deck_name.value:
                    import_deck_name.value = Path(filename).stem
                render_import_preview()

            ui.upload(
                label="Pilih berkas Markdown",
                on_upload=handle_upload,
                auto_upload=True,
                max_file_size=_MAX_MARKDOWN_SIZE,
            ).props('accept=".md,text/markdown"').classes("w-full")
            import_deck_name.on_value_change(lambda _: render_import_preview())

        with ui.tab_panel(ai_tab):
            ui.label("Buat dek dengan Gemini").classes("text-2xl font-semibold")
            ui.label(
                "Kartu dibuat dalam bahasa Indonesia. Tinjau hasil sebelum menyimpan."
            ).classes("text-slate-600")
            ai_topic = ui.input("Topik").classes("w-full")
            ai_deck_name = ui.input("Nama dek").classes("w-full")
            ai_count = ui.number(
                "Jumlah kartu",
                value=10,
                min=5,
                max=30,
                step=1,
            ).classes("w-full")
            ai_key = ui.input(
                "Kunci API Gemini",
                password=True,
                password_toggle_button=True,
                placeholder=(
                    "Kosongkan jika GEMINI_API_KEY sudah tersedia di .env"
                ),
            ).classes("w-full")
            remember_key = ui.checkbox("Simpan kunci ke .env untuk penggunaan berikutnya")
            ai_status = ui.label().classes("text-slate-600")
            ai_preview = ui.column().classes("w-full")
            ai_generate_button = ui.button("Buat pratinjau", icon="auto_awesome")

    def update_deck_selectors() -> None:
        options = {deck.id: deck.name for deck in actions.list_decks()}
        for selector in (add_deck_select, card_deck_select, study_selector):
            selector.options = options
            if selector.value not in options:
                selector.value = next(iter(options), None)
            selector.update()
        render_card_list()
        render_study()

    def render_metric(label: str, value: str | int) -> None:
        with ui.card().classes("min-w-32 flex-grow bg-slate-50 shadow-none"):
            ui.label(str(value)).classes("text-2xl font-bold text-indigo-700")
            ui.label(label).classes("text-sm text-slate-600")

    def open_deck_cards(deck_id: str) -> None:
        card_deck_select.value = deck_id
        tabs.value = card_tab
        render_card_list()

    def open_deck_study(deck_id: str) -> None:
        study_selector.value = deck_id
        tabs.value = study_tab
        start_study()

    def render_decks() -> None:
        deck_list.clear()
        deck_summary.clear()
        decks = actions.list_decks()
        if not decks:
            with deck_list:
                ui.label("Belum ada dek. Buat dek baru untuk mulai belajar.").classes(
                    "text-slate-500"
                )
        else:
            summaries = [actions.deck_stats(deck) for deck in decks]
            totals = {
                "Dek": len(decks),
                "Kartu": sum(stats.total_cards for stats in summaries),
                "Jatuh tempo": sum(stats.due_today for stats in summaries),
                "Dikuasai": sum(stats.mastered_cards for stats in summaries),
            }
            with deck_summary:
                for label, value in totals.items():
                    render_metric(label, value)
            with deck_list:
                for deck, stats in zip(decks, summaries):
                    with ui.card().classes("w-full"):
                        with ui.row().classes("w-full items-center justify-between"):
                            with ui.column().classes("gap-0"):
                                ui.label(deck.name).classes("text-xl font-semibold")
                                ui.label(
                                    f"{stats.total_cards} kartu dalam dek ini"
                                ).classes("text-sm text-slate-500")
                            with ui.row().classes("flex-wrap"):
                                ui.button(
                                    "Lihat kartu",
                                    icon="style",
                                    on_click=lambda deck_id=deck.id: open_deck_cards(
                                        deck_id
                                    ),
                                ).props("flat")
                                ui.button(
                                    "Mulai belajar",
                                    icon="school",
                                    on_click=lambda deck_id=deck.id: open_deck_study(
                                        deck_id
                                    ),
                                ).props("flat color=primary")
                                ui.button(
                                    "Hapus",
                                    icon="delete",
                                    on_click=lambda deck_id=deck.id, name=deck.name: (
                                        ask_confirmation(
                                            f"Hapus dek {name!r} beserta semua kartunya?",
                                            lambda: delete_deck(deck_id),
                                        )
                                    ),
                                ).props("flat color=negative")
                        with ui.row().classes("w-full flex-wrap"):
                            render_metric("Kartu baru", stats.new_cards)
                            render_metric("Jatuh tempo", stats.due_today)
                            render_metric("Sedang dipelajari", stats.learning_cards)
                            render_metric("Dikuasai", stats.mastered_cards)
                            render_metric("Total lupa", stats.total_lapses)
                            render_metric(
                                "Rata-rata kemudahan",
                                (
                                    f"{stats.average_ease_factor:.2f}"
                                    if stats.total_cards
                                    else "—"
                                ),
                            )
                        mastery = (
                            stats.mastered_cards / stats.total_cards
                            if stats.total_cards
                            else 0
                        )
                        with ui.row().classes("w-full items-center gap-4"):
                            ui.label(f"Penguasaan · {mastery:.0%}").classes(
                                "min-w-36 text-sm font-medium"
                            )
                            ui.linear_progress(value=mastery).classes("flex-grow")
        update_deck_selectors()

    def create_deck() -> None:
        try:
            deck = actions.create_deck(deck_name_input.value or "")
        except ValueError as error:
            notify_error(error)
            return
        deck_name_input.value = ""
        ui.notify(f'Dek "{deck.name}" berhasil dibuat.', type="positive")
        render_decks()

    def delete_deck(deck_id: str) -> None:
        if actions.delete_deck(deck_id):
            ui.notify("Dek berhasil dihapus.", type="positive")
            render_decks()
        else:
            ui.notify("Dek tidak ditemukan.", type="negative")

    def add_card() -> None:
        deck_id = add_deck_select.value
        if not deck_id:
            ui.notify("Pilih dek tujuan terlebih dahulu.", type="warning")
            return
        try:
            actions.add_card(
                deck_id,
                card_front_input.value or "",
                card_back_input.value or "",
            )
        except ValueError as error:
            notify_error(error)
            return
        card_front_input.value = ""
        card_back_input.value = ""
        ui.notify("Kartu berhasil ditambahkan.", type="positive")
        render_decks()

    def render_card_list() -> None:
        if card_list is None:
            return
        card_list.clear()
        deck_id = card_deck_select.value
        if not deck_id:
            with card_list:
                ui.label("Buat atau pilih dek terlebih dahulu.")
            return
        try:
            deck = actions.get_deck(deck_id)
        except ValueError as error:
            with card_list:
                ui.label(str(error)).classes("text-negative")
            return

        now = datetime.now(timezone.utc)
        query = (card_search.value or "").strip().casefold()
        filtered = [
            card
            for card in deck.cards
            if (
                not query
                or query in card.front.casefold()
                or query in card.back.casefold()
            )
            and (
                not due_only.value
                or parse_utc(card.stats.next_review) <= now
            )
        ]
        page = card_state["page"]
        max_page = max(0, (len(filtered) - 1) // _PAGE_SIZE)
        page = min(page, max_page)
        card_state["page"] = page
        visible_cards = filtered[page * _PAGE_SIZE : (page + 1) * _PAGE_SIZE]
        with card_list:
            ui.label(
                f"{len(filtered)} hasil · halaman {page + 1}/{max_page + 1}"
            ).classes("text-sm text-slate-500")
            if not filtered:
                ui.label("Tidak ada kartu yang cocok dengan pencarian/filter.").classes(
                    "text-slate-500"
                )
                return
            for card in visible_cards:
                with ui.card().classes("w-full"):
                    with ui.row().classes("w-full items-center justify-between"):
                        ui.markdown(card.front).classes("min-w-0 flex-grow")
                        with ui.row():
                            ui.button(
                                "Detail",
                                icon="visibility",
                                on_click=lambda item=card: show_card_details(item),
                            ).props("flat")
                            ui.button(
                                "Hapus",
                                icon="delete",
                                on_click=lambda item=card, current_deck=deck: (
                                    ask_confirmation(
                                        "Hapus kartu yang dipilih?",
                                        lambda: delete_card(current_deck.id, item.id),
                                    )
                                ),
                            ).props("flat color=negative")
            with ui.row().classes("items-center justify-center"):
                ui.button(
                    "Sebelumnya",
                    icon="chevron_left",
                    on_click=lambda: change_card_page(-1),
                ).props("flat").set_enabled(page > 0)
                ui.label(f"{page + 1} / {max_page + 1}")
                ui.button(
                    "Berikutnya",
                    icon="chevron_right",
                    on_click=lambda: change_card_page(1),
                ).props("flat").set_enabled(page < max_page)

    card_state = {"page": 0}

    def change_card_page(offset: int) -> None:
        card_state["page"] += offset
        render_card_list()

    def delete_card(deck_id: str, card_id: str) -> None:
        try:
            actions.delete_card(deck_id, card_id)
        except ValueError as error:
            notify_error(error)
            return
        ui.notify("Kartu berhasil dihapus.", type="positive")
        render_card_list()
        render_decks()

    def render_study() -> None:
        if study_content is None:
            return
        study_content.clear()
        deck_id = study_selector.value
        if not deck_id:
            with study_content:
                ui.label("Buat dek terlebih dahulu untuk memulai sesi.")
            return
        if not study_state["cards"]:
            with study_content:
                ui.button("Mulai sesi belajar", icon="school", on_click=start_study)
            return
        cards = study_state["cards"]
        index = study_state["index"]
        if index >= len(cards):
            study_state["cards"] = []
            with study_content:
                ui.label("Sesi belajar selesai. Kemajuan sudah disimpan.").classes(
                    "text-lg text-positive"
                )
                ui.button("Mulai sesi baru", on_click=render_study)
            return

        card = cards[index]
        with study_content:
            ui.label(f"Kartu {index + 1} dari {len(cards)}").classes(
                "text-sm text-slate-500"
            )
            with ui.card().classes("w-full min-h-48 justify-center"):
                ui.markdown(card.front).classes("text-xl")
                if study_state["revealed"]:
                    ui.separator()
                    ui.markdown(card.back)
            if study_state["revealed"]:
                ui.label("Bagaimana ingatan Anda?").classes("font-medium")
                with ui.row().classes("flex-wrap"):
                    for rating, label, color in (
                        (1, "Ulangi", "negative"),
                        (2, "Sulit", "warning"),
                        (3, "Baik", "positive"),
                        (4, "Mudah", "primary"),
                    ):
                        ui.button(
                            label,
                            on_click=lambda value=rating: rate_card(value),
                        ).props(f"color={color}")
                    ui.button("Akhiri sesi", on_click=stop_study).props("flat")
            else:
                with ui.row():
                    ui.button("Lihat jawaban", on_click=reveal_answer)
                    ui.button("Kembali", on_click=stop_study).props("flat")

    study_state: dict[str, object] = {
        "cards": [],
        "index": 0,
        "revealed": False,
    }

    def start_study() -> None:
        deck_id = study_selector.value
        if not deck_id:
            ui.notify("Pilih dek terlebih dahulu.", type="warning")
            return
        try:
            deck = actions.get_deck(deck_id)
        except ValueError as error:
            notify_error(error)
            return
        due_cards = actions.due_cards(deck)
        if not due_cards:
            ui.notify("Tidak ada kartu yang jatuh tempo.", type="positive")
            return
        study_state.update(cards=due_cards, index=0, revealed=False)
        render_study()

    def reveal_answer() -> None:
        study_state["revealed"] = True
        render_study()

    def rate_card(rating: int) -> None:
        deck_id = study_selector.value
        cards = study_state["cards"]
        index = study_state["index"]
        if not deck_id or not isinstance(cards, list) or not cards:
            return
        card = cards[index]
        try:
            actions.review_card(deck_id, card.id, rating)
        except ValueError as error:
            notify_error(error)
            return
        study_state["index"] = index + 1
        study_state["revealed"] = False
        render_study()
        render_decks()

    def stop_study() -> None:
        study_state.update(cards=[], index=0, revealed=False)
        ui.notify("Sesi dihentikan. Penilaian sebelumnya tetap tersimpan.")
        render_study()

    def render_import_preview() -> None:
        import_preview.clear()
        content = import_state["content"]
        deck_name = (import_deck_name.value or "").strip()
        if not content:
            with import_preview:
                ui.label("Pratinjau akan muncul setelah berkas dipilih.").classes(
                    "text-slate-500"
                )
            return
        if not deck_name:
            with import_preview:
                ui.label("Masukkan nama dek tujuan untuk melihat pratinjau.").classes(
                    "text-slate-500"
                )
            return
        try:
            preview = actions.preview_markdown_import(content, deck_name)
        except ValueError as error:
            with import_preview:
                ui.label(str(error)).classes("text-negative")
            return
        with import_preview:
            ui.label(f"Berkas: {import_state['filename']}").classes(
                "text-sm text-slate-500"
            )
            ui.label(
                f"Total: {preview.total_cards} · Kartu baru: "
                f"{len(preview.new_cards)} · Duplikat dilewati: "
                f"{preview.duplicate_count}"
            ).classes("font-medium")
            if not preview.new_cards:
                ui.label("Tidak ada kartu baru untuk diimpor.").classes(
                    "text-slate-500"
                )
                return
            with ui.column().classes("w-full"):
                for index, card in enumerate(
                    preview.new_cards[:_PREVIEW_LIMIT],
                    start=1,
                ):
                    with ui.card().classes("w-full"):
                        ui.markdown(f"**{index}. Sisi depan**\n\n{card.front}")
                        ui.markdown(f"**Sisi belakang**\n\n{card.back}")
            if len(preview.new_cards) > _PREVIEW_LIMIT:
                ui.label(
                    f"... dan {len(preview.new_cards) - _PREVIEW_LIMIT} "
                    "kartu baru lainnya."
                ).classes("text-sm text-slate-500")

            def save_import() -> None:
                try:
                    deck, added = actions.import_markdown_content(
                        content,
                        deck_name,
                    )
                except ValueError as error:
                    notify_error(error)
                    return
                ui.notify(
                    f"{added} kartu baru diimpor ke dek {deck.name}.",
                    type="positive",
                )
                import_state.update(content="", filename="")
                import_preview.clear()
                render_decks()

            ui.button(
                f"Impor {len(preview.new_cards)} kartu baru",
                icon="file_download",
                on_click=lambda: ask_confirmation(
                    f"Impor {len(preview.new_cards)} kartu baru ke dek "
                    f"{deck_name!r}?",
                    save_import,
                ),
            )

    def render_ai_preview() -> None:
        ai_preview.clear()
        generated = ai_state["deck"]
        if generated is None:
            return
        with ai_preview:
            ui.label(
                f"{len(generated.cards)} kartu untuk dek {generated.name}"
            ).classes("font-semibold")
            for index, card in enumerate(generated.cards, start=1):
                with ui.card().classes("w-full"):
                    ui.markdown(f"**{index}. Sisi depan**\n\n{card.front}")
                    ui.markdown(f"**Sisi belakang**\n\n{card.back}")

            def save_generated() -> None:
                try:
                    deck, saved_count = actions.save_generated_deck(generated)
                except ValueError as error:
                    notify_error(error)
                    return
                ui.notify(
                    f"{saved_count} kartu baru disimpan ke dek {deck.name}.",
                    type="positive",
                )
                ai_state["deck"] = None
                render_ai_preview()
                render_decks()

            with ui.row():
                ui.button(
                    "Simpan ke dek",
                    icon="save",
                    on_click=lambda: ask_confirmation(
                        f"Simpan kartu-kartu ini ke dek {generated.name!r}?",
                        save_generated,
                    ),
                ).props("color=positive")
                ui.button(
                    "Buang pratinjau",
                    icon="delete",
                    on_click=discard_generated,
                ).props("flat")

    ai_state: dict[str, object] = {"deck": None}

    async def generate_deck() -> None:
        topic = (ai_topic.value or "").strip()
        deck_name = (ai_deck_name.value or "").strip()
        card_count = ai_count.value
        api_key = (ai_key.value or "").strip() or ai_service.configured_api_key()
        if not topic or not deck_name:
            ui.notify("Topik dan nama dek harus diisi.", type="warning")
            return
        if not isinstance(card_count, (int, float)) or not 5 <= card_count <= 30:
            ui.notify("Jumlah kartu harus antara 5 dan 30.", type="warning")
            return
        if not api_key:
            ui.notify("Masukkan kunci API Gemini atau siapkan GEMINI_API_KEY.", type="warning")
            return
        ai_generate_button.disable()
        ai_status.text = "Sedang membuat kartu. Proses dapat memerlukan hingga 60 detik..."
        try:
            if remember_key.value and ai_key.value:
                set_key(".env", "GEMINI_API_KEY", api_key)
            generated = await run.io_bound(
                actions.generate_deck,
                topic,
                deck_name,
                int(card_count),
                api_key,
            )
        except (AIServiceError, ValueError, OSError) as error:
            ai_status.text = f"Gagal membuat dek: {error}"
            ui.notify("Pembuatan dek gagal. Periksa pesan di halaman ini.", type="negative")
        else:
            ai_state["deck"] = generated
            ai_key.value = ""
            ai_status.text = "Pratinjau siap. Tinjau kartu sebelum menyimpan."
            render_ai_preview()
        finally:
            ai_generate_button.enable()

    def discard_generated() -> None:
        ai_state["deck"] = None
        ai_status.text = "Pratinjau dibuang; tidak ada kartu yang disimpan."
        render_ai_preview()

    def reset_card_page() -> None:
        card_state["page"] = 0
        render_card_list()

    deck_create_button.on_click(create_deck)
    card_deck_select.on_value_change(lambda _: reset_card_page())
    card_search.on_value_change(lambda _: reset_card_page())
    due_only.on_value_change(lambda _: reset_card_page())
    study_selector.on_value_change(lambda _: render_study())
    ai_generate_button.on_click(generate_deck)
    render_decks()
