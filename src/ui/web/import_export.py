from pathlib import Path

from nicegui import ui
from nicegui.events import UploadEventArguments

from src.ui.web.common import ask_confirmation, empty_state
from src.ui.web.context import WebContext

_PREVIEW_LIMIT = 5
_MAX_MARKDOWN_SIZE = 2 * 1024 * 1024


def build_panel(ctx: WebContext) -> None:
    actions = ctx.actions

    with ui.column().classes("w-full gap-1"):
        ui.label("Impor dek Markdown").classes("text-2xl font-semibold")
        ui.label(
            "Pilih berkas .md untuk melihat kartu baru dan duplikat sebelum impor."
        ).classes("text-sm qd-muted")

    name_input = (
        ui.input(
            "Nama dek tujuan",
            value=ctx.state.import_deck_name,
            placeholder="Nama dek",
        )
        .props("outlined dense")
        .classes("w-full")
    )
    name_input.on_value_change(lambda e: _set_deck_name(ctx, e.value))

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
        ctx.state.import_content = content
        ctx.state.import_filename = filename
        if not ctx.state.import_deck_name:
            ctx.state.import_deck_name = Path(filename).stem
            ctx.syncing = True
            try:
                name_input.value = ctx.state.import_deck_name
            finally:
                ctx.syncing = False
        ctx.refresh("import")

    ui.upload(
        label="Pilih berkas Markdown",
        on_upload=handle_upload,
        auto_upload=True,
        max_file_size=_MAX_MARKDOWN_SIZE,
    ).props('accept=".md,text/markdown"').classes("w-full")

    def save_import(content: str, deck_name: str) -> None:
        try:
            deck, added = actions.import_markdown_content(content, deck_name)
        except ValueError as error:
            ui.notify(str(error), type="negative")
            return
        ui.notify(
            f"{added} kartu baru diimpor ke dek {deck.name}.", type="positive"
        )
        ctx.state.import_content = ""
        ctx.state.import_filename = ""
        ctx.sync_selectors()
        ctx.refresh("import", "decks")

    def render_preview() -> None:
        content = ctx.state.import_content
        deck_name = (ctx.state.import_deck_name or "").strip()

        if not content:
            empty_state(
                "Pratinjau akan muncul setelah berkas dipilih.", "upload_file"
            )
            return
        if not deck_name:
            empty_state(
                "Masukkan nama dek tujuan untuk melihat pratinjau.", "edit"
            )
            return

        try:
            preview = actions.preview_markdown_import(content, deck_name)
        except ValueError as error:
            ui.label(str(error)).classes("text-negative")
            return

        with ui.card().classes("w-full qd-card").props("flat bordered"):
            ui.label(f"Berkas: {ctx.state.import_filename}").classes(
                "text-xs qd-muted"
            )
            ui.label(
                f"Total: {preview.total_cards} · Kartu baru: "
                f"{len(preview.new_cards)} · Duplikat dilewati: "
                f"{preview.duplicate_count}"
            ).classes("font-medium")
            if not preview.new_cards:
                ui.label("Tidak ada kartu baru untuk diimpor.").classes(
                    "text-sm qd-muted"
                )
                return
            for index, card in enumerate(
                preview.new_cards[:_PREVIEW_LIMIT], start=1
            ):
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
            if len(preview.new_cards) > _PREVIEW_LIMIT:
                ui.label(
                    f"... dan {len(preview.new_cards) - _PREVIEW_LIMIT} "
                    "kartu baru lainnya."
                ).classes("text-xs qd-muted")
            ui.button(
                f"Impor {len(preview.new_cards)} kartu baru",
                icon="file_download",
                on_click=lambda: ask_confirmation(
                    f"Impor {len(preview.new_cards)} kartu baru ke dek "
                    f"{deck_name!r}?",
                    lambda: save_import(content, deck_name),
                    confirm_color="primary",
                ),
            ).props("unelevated")

    with ui.column().classes("w-full gap-3 mt-2"):
        @ui.refreshable
        def import_preview() -> None:
            render_preview()

        import_preview()

    ctx.refreshers["import"] = import_preview.refresh


def _set_deck_name(ctx: WebContext, value: str | None) -> None:
    if ctx.syncing:
        return
    ctx.state.import_deck_name = value or ""
    ctx.refresh("import")
