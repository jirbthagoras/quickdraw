import threading

import customtkinter as ctk

from src.services.ai_service import AIServiceError
from src.ui.desktop import theme
from src.ui.desktop.common import (
    clear_children,
    confirm,
    empty_state,
    font,
    truncate,
)

_COUNT_VALUES = [str(value) for value in range(5, 31)]


class AIView(ctk.CTkFrame):
    def __init__(self, master, ctx) -> None:
        super().__init__(master, fg_color="transparent")
        self.ctx = ctx
        self._running = False

        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(2, weight=1)

        header = ctk.CTkFrame(self, fg_color="transparent")
        header.grid(row=0, column=0, sticky="ew", padx=24, pady=(20, 8))
        ctk.CTkLabel(
            header,
            text="Buat dek dengan Gemini",
            font=font(26, "bold"),
            text_color=theme.COLORS["text"],
        ).pack(anchor="w")
        ctk.CTkLabel(
            header,
            text="Kartu dibuat dalam bahasa Indonesia. Tinjau hasil sebelum menyimpan.",
            font=font(13),
            text_color=theme.COLORS["muted"],
        ).pack(anchor="w")

        self._build_form()

        self.preview_scroll = ctk.CTkScrollableFrame(self, fg_color="transparent")
        self.preview_scroll.grid(
            row=2, column=0, sticky="nsew", padx=16, pady=(4, 16)
        )
        self.preview_frame = ctk.CTkFrame(self.preview_scroll, fg_color="transparent")
        self.preview_frame.pack(fill="x", expand=True)
        self.preview_frame.grid_columnconfigure(0, weight=1)

        self.refresh()

    def on_show(self) -> None:
        self.refresh()

    def _build_form(self) -> None:
        form = ctk.CTkFrame(self, fg_color=theme.COLORS["panel"], corner_radius=14)
        form.grid(row=1, column=0, sticky="ew", padx=24, pady=8)
        form.grid_columnconfigure(0, weight=3)
        form.grid_columnconfigure(1, weight=2)

        def field_label(row: int, column: int, text: str) -> None:
            ctk.CTkLabel(
                form,
                text=text,
                font=font(12, "bold"),
                text_color=theme.COLORS["muted"],
                anchor="w",
            ).grid(row=row, column=column, sticky="ew", padx=16, pady=(10, 0))

        def entry(row: int, column: int, placeholder: str = "") -> ctk.CTkEntry:
            widget = ctk.CTkEntry(
                form,
                placeholder_text=placeholder,
                height=36,
                corner_radius=10,
                font=font(13),
                fg_color=theme.COLORS["panel_alt"],
                border_color=theme.COLORS["border"],
            )
            widget.grid(row=row, column=column, sticky="ew", padx=16, pady=(2, 4))
            return widget

        field_label(0, 0, "Topik")
        self.topic_entry = entry(1, 0, "mis. Fotosintesis untuk kelas 11")
        field_label(0, 1, "Nama dek")
        self.deck_name_entry = entry(1, 1, "mis. Biologi \u2013 Fotosintesis")

        field_label(2, 0, "Jumlah kartu")
        self.count_menu = ctk.CTkOptionMenu(
            form,
            values=_COUNT_VALUES,
            height=36,
            corner_radius=10,
            font=font(13),
            fg_color=theme.COLORS["panel_alt"],
            button_color=theme.COLORS["panel_alt"],
            button_hover_color=theme.COLORS["border"],
            text_color=theme.COLORS["text"],
            dropdown_fg_color=theme.COLORS["panel"],
        )
        self.count_menu.set("10")
        self.count_menu.grid(row=3, column=0, sticky="w", padx=16, pady=(2, 4))

        field_label(2, 1, "Kunci API")
        self.key_status = ctk.CTkLabel(
            form,
            text="",
            font=font(12),
            anchor="w",
            justify="left",
            wraplength=260,
        )
        self.key_status.grid(
            row=3, column=1, sticky="ew", padx=16, pady=(2, 4)
        )

        self.status = ctk.CTkLabel(
            form,
            text="",
            font=font(12),
            text_color=theme.COLORS["muted"],
            anchor="w",
        )
        self.status.grid(
            row=4, column=0, columnspan=2, sticky="ew", padx=16, pady=(2, 0)
        )

        self.progress = ctk.CTkProgressBar(
            form,
            height=6,
            corner_radius=4,
            mode="indeterminate",
            progress_color=theme.COLORS["primary"],
            fg_color=theme.COLORS["panel_alt"],
        )
        self.progress.grid(
            row=5, column=0, columnspan=2, sticky="ew", padx=16, pady=(6, 0)
        )
        self.progress.set(0)
        self.progress.grid_remove()

        self.generate_button = ctk.CTkButton(
            form,
            text="Buat pratinjau",
            height=38,
            corner_radius=10,
            font=font(13, "bold"),
            fg_color=theme.COLORS["primary"],
            hover_color=theme.COLORS["primary_hover"],
            command=self._generate,
        )
        self.generate_button.grid(
            row=6, column=0, sticky="w", padx=16, pady=(8, 14)
        )

    def refresh(self) -> None:
        self._refresh_key_status()
        self._render_preview()

    def _refresh_key_status(self) -> None:
        if self.ctx.ai_service.configured_api_key():
            self.key_status.configure(
                text="Terhubung melalui GEMINI_API_KEY di .env",
                text_color=theme.COLORS["success"],
            )
        else:
            self.key_status.configure(
                text="GEMINI_API_KEY belum diatur di .env",
                text_color=theme.COLORS["danger"],
            )

    def _generate(self) -> None:
        if self._running:
            return
        topic = (self.topic_entry.get() or "").strip()
        deck_name = (self.deck_name_entry.get() or "").strip()
        api_key = self.ctx.ai_service.configured_api_key() or ""

        if not topic or not deck_name:
            self.ctx.notify("Topik dan nama dek harus diisi.", "warning")
            return
        try:
            card_count = int((self.count_menu.get() or "").strip())
        except ValueError:
            card_count = 0
        if not 5 <= card_count <= 30:
            self.ctx.notify("Jumlah kartu harus antara 5 dan 30.", "warning")
            return
        if not api_key:
            self.status.configure(
                text="GEMINI_API_KEY belum diatur di berkas .env.",
                text_color=theme.COLORS["danger"],
            )
            self.ctx.notify(
                "Tambahkan GEMINI_API_KEY ke berkas .env terlebih dahulu.",
                "warning",
            )
            return

        self._running = True
        self.generate_button.configure(state="disabled")
        self.progress.grid()
        self.progress.start()
        self.status.configure(
            text="Sedang membuat kartu. Proses dapat memerlukan hingga 60 detik\u2026",
            text_color=theme.COLORS["muted"],
        )

        def worker() -> None:
            try:
                deck = self.ctx.actions.generate_deck(
                    topic, deck_name, card_count, api_key
                )
            except (AIServiceError, ValueError, OSError) as error:
                self.ctx.app.after(0, lambda err=error: self._finish_error(err))
            except Exception as error:  # noqa: BLE001 - surface unexpected failures
                self.ctx.app.after(0, lambda err=error: self._finish_error(err))
            else:
                self.ctx.app.after(0, lambda deck=deck: self._finish_ok(deck))

        threading.Thread(target=worker, daemon=True).start()

    def _finish_ok(self, deck) -> None:
        self._running = False
        self.progress.stop()
        self.progress.set(0)
        self.progress.grid_remove()
        self.generate_button.configure(state="normal")
        self.ctx.state.ai_deck = deck
        self.status.configure(
            text="Pratinjau siap. Tinjau kartu sebelum menyimpan.",
            text_color=theme.COLORS["success"],
        )
        self._render_preview()

    def _finish_error(self, error: Exception) -> None:
        self._running = False
        self.progress.stop()
        self.progress.set(0)
        self.progress.grid_remove()
        self.generate_button.configure(state="normal")
        self.status.configure(
            text=f"Gagal membuat dek: {error}",
            text_color=theme.COLORS["danger"],
        )
        self.ctx.notify("Pembuatan dek gagal. Periksa pesan di halaman ini.", "error")

    def _save_generated(self) -> None:
        generated = self.ctx.state.ai_deck
        if generated is None:
            return
        try:
            deck, saved_count = self.ctx.actions.save_generated_deck(generated)
        except ValueError as error:
            self.ctx.notify(str(error), "error")
            return
        self.ctx.notify(
            f"{saved_count} kartu baru disimpan ke dek {deck.name}.", "success"
        )
        self.ctx.state.ai_deck = None
        self.status.configure(
            text="Kartu disimpan.", text_color=theme.COLORS["success"]
        )
        self.ctx.refresh("ai", "decks", "cards", "study")

    def _discard_generated(self) -> None:
        self.ctx.state.ai_deck = None
        self.status.configure(
            text="Pratinjau dibuang; tidak ada kartu yang disimpan.",
            text_color=theme.COLORS["muted"],
        )
        self._render_preview()

    def _render_preview(self) -> None:
        clear_children(self.preview_frame)
        generated = self.ctx.state.ai_deck
        if generated is None:
            empty_state(
                self.preview_frame,
                "Hasil generasi akan muncul di sini untuk ditinjau sebelum disimpan.",
            )
            return

        head = ctk.CTkFrame(
            self.preview_frame,
            fg_color=theme.COLORS["panel"],
            corner_radius=14,
            border_width=1,
            border_color=theme.COLORS["border"],
        )
        head.pack(fill="x", padx=8, pady=6)
        ctk.CTkLabel(
            head,
            text=f"{len(generated.cards)} kartu untuk dek {generated.name}",
            font=font(15, "bold"),
            text_color=theme.COLORS["text"],
            anchor="w",
        ).pack(fill="x", padx=16, pady=(12, 8))

        for index, card in enumerate(generated.cards, start=1):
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

        actions = ctk.CTkFrame(self.preview_frame, fg_color="transparent")
        actions.pack(anchor="w", padx=8, pady=(10, 6))
        ctk.CTkButton(
            actions,
            text="Simpan ke dek",
            height=38,
            corner_radius=10,
            font=font(13, "bold"),
            fg_color=theme.COLORS["success"],
            hover_color=theme.COLORS["success"],
            command=lambda: confirm(
                self,
                f"Simpan kartu-kartu ini ke dek {generated.name!r}?",
                self._save_generated,
                confirm_label="Simpan",
                danger=False,
            ),
        ).pack(side="left", padx=(0, 8))
        ctk.CTkButton(
            actions,
            text="Buang pratinjau",
            height=38,
            corner_radius=10,
            font=font(13),
            fg_color=theme.COLORS["panel_alt"],
            hover_color=theme.COLORS["border"],
            text_color=theme.COLORS["text"],
            command=self._discard_generated,
        ).pack(side="left")
