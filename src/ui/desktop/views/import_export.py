from pathlib import Path
import tkinter as tk
from tkinter import filedialog

import customtkinter as ctk

from src.ui.desktop import theme
from src.ui.desktop.common import (
    clear_children,
    confirm,
    empty_state,
    font,
    truncate,
)

_PREVIEW_LIMIT = 5
_MAX_MARKDOWN_SIZE = 2 * 1024 * 1024


class ImportView(ctk.CTkFrame):
    def __init__(self, master, ctx) -> None:
        super().__init__(master, fg_color="transparent")
        self.ctx = ctx
        self._preview_job = None

        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(3, weight=1)

        header = ctk.CTkFrame(self, fg_color="transparent")
        header.grid(row=0, column=0, sticky="ew", padx=24, pady=(20, 8))
        ctk.CTkLabel(
            header,
            text="Impor dek Markdown",
            font=font(26, "bold"),
            text_color=theme.COLORS["text"],
        ).pack(anchor="w")
        ctk.CTkLabel(
            header,
            text="Pilih berkas .md untuk melihat kartu baru dan duplikat sebelum impor.",
            font=font(13),
            text_color=theme.COLORS["muted"],
        ).pack(anchor="w")

        form = ctk.CTkFrame(self, fg_color=theme.COLORS["panel"], corner_radius=14)
        form.grid(row=1, column=0, sticky="ew", padx=24, pady=8)
        form.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(
            form,
            text="Nama dek tujuan",
            font=font(12, "bold"),
            text_color=theme.COLORS["muted"],
            anchor="w",
        ).grid(row=0, column=0, sticky="ew", padx=16, pady=(12, 0))

        self._name_var = tk.StringVar(value=self.ctx.state.import_deck_name)
        self._name_var.trace_add("write", lambda *_: self._schedule_preview())
        self.name_entry = ctk.CTkEntry(
            form,
            textvariable=self._name_var,
            placeholder_text="Nama dek",
            height=36,
            corner_radius=10,
            font=font(13),
            fg_color=theme.COLORS["panel_alt"],
            border_color=theme.COLORS["border"],
        )
        self.name_entry.grid(row=1, column=0, sticky="ew", padx=16, pady=(2, 8))

        ctk.CTkButton(
            form,
            text="Pilih berkas .md",
            height=38,
            corner_radius=10,
            font=font(13, "bold"),
            fg_color=theme.COLORS["primary"],
            hover_color=theme.COLORS["primary_hover"],
            command=self._choose_file,
        ).grid(row=2, column=0, sticky="w", padx=16, pady=(0, 14))

        self.preview_scroll = ctk.CTkScrollableFrame(self, fg_color="transparent")
        self.preview_scroll.grid(
            row=3, column=0, sticky="nsew", padx=16, pady=(4, 16)
        )
        self.preview_frame = ctk.CTkFrame(self.preview_scroll, fg_color="transparent")
        self.preview_frame.pack(fill="x", expand=True)
        self.preview_frame.grid_columnconfigure(0, weight=1)

        self.refresh()

    def on_show(self) -> None:
        self.refresh()

    def _schedule_preview(self) -> None:
        if self._preview_job is not None:
            self.after_cancel(self._preview_job)
        self._preview_job = self.after(300, self._apply_name)

    def _apply_name(self) -> None:
        self._preview_job = None
        self.ctx.state.import_deck_name = self._name_var.get()
        self._render_preview()

    def refresh(self) -> None:
        self._render_preview()

    def _choose_file(self) -> None:
        path = filedialog.askopenfilename(
            title="Pilih berkas Markdown",
            filetypes=[("Markdown", "*.md"), ("Semua berkas", "*.*")],
        )
        if not path:
            return
        filename = Path(path).name
        if Path(filename).suffix.casefold() != ".md":
            self.ctx.notify("Pilih berkas dengan ekstensi .md.", "error")
            return
        try:
            size = Path(path).stat().st_size
        except OSError as error:
            self.ctx.notify(f"Gagal membaca berkas: {error}", "error")
            return
        if size > _MAX_MARKDOWN_SIZE:
            self.ctx.notify("Berkas Markdown maksimal 2 MB.", "error")
            return
        try:
            content = Path(path).read_text(encoding="utf-8-sig")
        except UnicodeDecodeError:
            self.ctx.notify("Berkas harus menggunakan UTF-8.", "error")
            return
        except OSError as error:
            self.ctx.notify(f"Gagal membaca berkas: {error}", "error")
            return

        state = self.ctx.state
        state.import_content = content
        state.import_filename = filename
        if not state.import_deck_name:
            state.import_deck_name = Path(filename).stem
            self._name_var.set(state.import_deck_name)
        self.refresh()

    def _save_import(self, content: str, deck_name: str) -> None:
        try:
            deck, added = self.ctx.actions.import_markdown_content(content, deck_name)
        except ValueError as error:
            self.ctx.notify(str(error), "error")
            return
        self.ctx.notify(
            f"{added} kartu baru diimpor ke dek {deck.name}.", "success"
        )
        self.ctx.state.import_content = ""
        self.ctx.state.import_filename = ""
        self._name_var.set("")
        self.ctx.refresh("import", "decks", "cards", "study")

    def _render_preview(self) -> None:
        clear_children(self.preview_frame)
        state = self.ctx.state
        content = state.import_content
        deck_name = (state.import_deck_name or "").strip()

        if not content:
            empty_state(
                self.preview_frame,
                "Pratinjau akan muncul setelah berkas dipilih.",
            )
            return
        if not deck_name:
            empty_state(
                self.preview_frame,
                "Masukkan nama dek tujuan untuk melihat pratinjau.",
            )
            return

        try:
            preview = self.ctx.actions.preview_markdown_import(content, deck_name)
        except ValueError as error:
            empty_state(self.preview_frame, str(error))
            return

        summary = ctk.CTkFrame(
            self.preview_frame,
            fg_color=theme.COLORS["panel"],
            corner_radius=14,
            border_width=1,
            border_color=theme.COLORS["border"],
        )
        summary.pack(fill="x", padx=8, pady=6)
        ctk.CTkLabel(
            summary,
            text=f"Berkas: {state.import_filename}",
            font=font(11),
            text_color=theme.COLORS["muted"],
            anchor="w",
        ).pack(fill="x", padx=16, pady=(12, 0))
        ctk.CTkLabel(
            summary,
            text=(
                f"Total: {preview.total_cards}  \u00b7  Kartu baru: "
                f"{len(preview.new_cards)}  \u00b7  Duplikat dilewati: "
                f"{preview.duplicate_count}"
            ),
            font=font(14, "bold"),
            text_color=theme.COLORS["text"],
            anchor="w",
        ).pack(fill="x", padx=16, pady=(2, 8))

        if not preview.new_cards:
            ctk.CTkLabel(
                summary,
                text="Tidak ada kartu baru untuk diimpor.",
                font=font(13),
                text_color=theme.COLORS["muted"],
                anchor="w",
            ).pack(fill="x", padx=16, pady=(0, 14))
            return

        for index, card in enumerate(
            preview.new_cards[:_PREVIEW_LIMIT], start=1
        ):
            card_frame = ctk.CTkFrame(
                self.preview_frame,
                fg_color=theme.COLORS["panel"],
                corner_radius=12,
                border_width=1,
                border_color=theme.COLORS["border"],
            )
            card_frame.pack(fill="x", padx=8, pady=4)
            ctk.CTkLabel(
                card_frame,
                text=f"Sisi depan #{index}",
                font=font(11, "bold"),
                text_color=theme.COLORS["muted"],
                anchor="w",
            ).pack(fill="x", padx=14, pady=(10, 0))
            ctk.CTkLabel(
                card_frame,
                text=truncate(card.front, 240),
                font=font(14),
                text_color=theme.COLORS["text"],
                anchor="w",
                justify="left",
                wraplength=620,
            ).pack(fill="x", padx=14, pady=(2, 0))
            ctk.CTkLabel(
                card_frame,
                text=f"Sisi belakang: {truncate(card.back, 200)}",
                font=font(12),
                text_color=theme.COLORS["muted"],
                anchor="w",
                justify="left",
                wraplength=620,
            ).pack(fill="x", padx=14, pady=(2, 10))

        if len(preview.new_cards) > _PREVIEW_LIMIT:
            ctk.CTkLabel(
                self.preview_frame,
                text=(
                    f"\u2026 dan {len(preview.new_cards) - _PREVIEW_LIMIT} "
                    "kartu baru lainnya."
                ),
                font=font(11),
                text_color=theme.COLORS["muted"],
                anchor="w",
            ).pack(fill="x", padx=16, pady=2)

        ctk.CTkButton(
            self.preview_frame,
            text=f"Impor {len(preview.new_cards)} kartu baru",
            height=40,
            corner_radius=10,
            font=font(13, "bold"),
            fg_color=theme.COLORS["primary"],
            hover_color=theme.COLORS["primary_hover"],
            command=lambda: confirm(
                self,
                f"Impor {len(preview.new_cards)} kartu baru ke dek "
                f"{deck_name!r}?",
                lambda: self._save_import(content, deck_name),
                confirm_label="Impor",
                danger=False,
            ),
        ).pack(anchor="w", padx=8, pady=(10, 6))
