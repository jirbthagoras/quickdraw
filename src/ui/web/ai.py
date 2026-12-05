from pathlib import Path

from dotenv import set_key
from nicegui import run, ui

from src.services.ai_service import AIServiceError
from src.ui.web.common import ask_confirmation
from src.ui.web.context import WebContext

_ENV_PATH = Path(__file__).resolve().parents[3] / ".env"


def build_panel(ctx: WebContext) -> None:
    actions = ctx.actions
    ai_service = ctx.ai_service

    with ui.column().classes("w-full gap-1"):
        ui.label("Buat dek dengan Gemini").classes("text-2xl font-semibold")
        ui.label(
            "Kartu dibuat dalam bahasa Indonesia. Tinjau hasil sebelum menyimpan."
        ).classes("text-sm qd-muted")

    with ui.card().classes("w-full qd-card").props("flat bordered"):
        topic_input = ui.input("Topik").props("outlined dense").classes("w-full")
        deck_name_input = (
            ui.input("Nama dek").props("outlined dense").classes("w-full")
        )
        count_input = ui.number(
            "Jumlah kartu",
            value=10,
            min=5,
            max=30,
            step=1,
        ).props("outlined dense").classes("w-full")
        api_key_input = (
            ui.input(
                "Kunci API Gemini",
                password=True,
                password_toggle_button=True,
                placeholder="Kosongkan jika GEMINI_API_KEY sudah tersedia di .env",
            )
            .props("outlined dense")
            .classes("w-full")
        )
        remember_key = ui.checkbox(
            "Simpan kunci ke .env untuk penggunaan berikutnya"
        )
        status_label = ui.label().classes("text-sm qd-muted")
        generate_button = ui.button("Buat pratinjau", icon="auto_awesome").props(
            "unelevated"
        )

    def render_preview() -> None:
        generated = ctx.state.ai_deck
        if generated is None:
            return
        with ui.card().classes("w-full qd-card").props("flat bordered"):
            ui.label(f"{len(generated.cards)} kartu untuk dek {generated.name}").classes(
                "font-semibold"
            )

            def save_generated() -> None:
                try:
                    deck, saved_count = actions.save_generated_deck(generated)
                except ValueError as error:
                    ui.notify(str(error), type="negative")
                    return
                ui.notify(
                    f"{saved_count} kartu baru disimpan ke dek {deck.name}.",
                    type="positive",
                )
                ctx.state.ai_deck = None
                ctx.sync_selectors()
                ctx.refresh("ai", "decks")

            def discard_generated() -> None:
                ctx.state.ai_deck = None
                status_label.text = "Pratinjau dibuang; tidak ada kartu yang disimpan."
                ctx.refresh("ai")

            for index, card in enumerate(generated.cards, start=1):
                with ui.card().classes("w-full qd-card").props("flat bordered"):
                    ui.label(f"Sisi depan #{index}").classes(
                        "text-xs font-semibold qd-muted"
                    )
                    ui.markdown(card.front)
                    ui.separator()
                    ui.label("Sisi belakang").classes(
                        "text-xs font-semibold qd-muted"
                    )
                    ui.markdown(card.back)

            with ui.row().classes("gap-2"):
                ui.button(
                    "Simpan ke dek",
                    icon="save",
                    on_click=lambda: ask_confirmation(
                        f"Simpan kartu-kartu ini ke dek {generated.name!r}?",
                        save_generated,
                        confirm_color="positive",
                    ),
                ).props("color=positive unelevated")
                ui.button(
                    "Buang pratinjau",
                    icon="delete",
                    on_click=discard_generated,
                ).props("flat")

    async def generate_deck() -> None:
        topic = (topic_input.value or "").strip()
        deck_name = (deck_name_input.value or "").strip()
        card_count = count_input.value
        api_key = (api_key_input.value or "").strip() or (
            ai_service.configured_api_key()
        )
        if not topic or not deck_name:
            ui.notify("Topik dan nama dek harus diisi.", type="warning")
            return
        if not isinstance(card_count, (int, float)) or not 5 <= card_count <= 30:
            ui.notify("Jumlah kartu harus antara 5 dan 30.", type="warning")
            return
        if not api_key:
            ui.notify(
                "Masukkan kunci API Gemini atau siapkan GEMINI_API_KEY.",
                type="warning",
            )
            return

        generate_button.disable()
        status_label.text = (
            "Sedang membuat kartu. Proses dapat memerlukan hingga 60 detik..."
        )
        try:
            if remember_key.value and api_key_input.value:
                set_key(str(_ENV_PATH), "GEMINI_API_KEY", api_key)
            generated = await run.io_bound(
                actions.generate_deck,
                topic,
                deck_name,
                int(card_count),
                api_key,
            )
        except (AIServiceError, ValueError, OSError) as error:
            status_label.text = f"Gagal membuat dek: {error}"
            ui.notify(
                "Pembuatan dek gagal. Periksa pesan di halaman ini.",
                type="negative",
            )
        else:
            ctx.state.ai_deck = generated
            api_key_input.value = ""
            status_label.text = "Pratinjau siap. Tinjau kartu sebelum menyimpan."
            ctx.refresh("ai")
        finally:
            generate_button.enable()

    generate_button.on_click(generate_deck)

    with ui.column().classes("w-full gap-3 mt-2"):
        @ui.refreshable
        def ai_preview() -> None:
            render_preview()

        ai_preview()

    ctx.refreshers["ai"] = ai_preview.refresh
