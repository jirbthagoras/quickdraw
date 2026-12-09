import customtkinter as ctk

from src.ui.desktop import theme
from src.ui.desktop.common import (
    card_text,
    clear_children,
    divider,
    font,
    text_height,
)

_RATINGS = (
    (1, "Ulangi", "1", theme.COLORS["danger"], theme.COLORS["danger_hover"]),
    (2, "Sulit", "2", theme.COLORS["warning"], theme.COLORS["warning"]),
    (3, "Baik", "3", theme.COLORS["success"], theme.COLORS["success"]),
    (4, "Mudah", "4", theme.COLORS["primary"], theme.COLORS["primary_hover"]),
)
_RATING_LABELS = {value: label for value, label, _, _, _ in _RATINGS}


class StudyView(ctk.CTkFrame):
    def __init__(self, master, ctx) -> None:
        super().__init__(master, fg_color="transparent")
        self.ctx = ctx
        self._deck_by_name: dict[str, str] = {}
        self._syncing = False

        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(3, weight=1)

        header = ctk.CTkFrame(self, fg_color="transparent")
        header.grid(row=0, column=0, sticky="ew", padx=24, pady=(20, 8))
        ctk.CTkLabel(
            header,
            text="Sesi belajar",
            font=font(26, "bold"),
            text_color=theme.COLORS["text"],
        ).pack(anchor="w")
        ctk.CTkLabel(
            header,
            text="Fokus pada satu kartu. Tekan Spasi untuk membuka jawaban.",
            font=font(13),
            text_color=theme.COLORS["muted"],
        ).pack(anchor="w")

        controls = ctk.CTkFrame(self, fg_color="transparent")
        controls.grid(row=1, column=0, sticky="ew", padx=24, pady=4)
        controls.grid_columnconfigure(0, weight=1)
        self.deck_menu = ctk.CTkOptionMenu(
            controls,
            values=["(belum ada)"],
            height=36,
            corner_radius=10,
            font=font(13),
            fg_color=theme.COLORS["panel_alt"],
            button_color=theme.COLORS["panel_alt"],
            button_hover_color=theme.COLORS["border"],
            text_color=theme.COLORS["text"],
            dropdown_fg_color=theme.COLORS["panel"],
            command=self._set_deck,
        )
        self.deck_menu.grid(row=0, column=0, sticky="ew")
        ctk.CTkButton(
            controls,
            text="Mulai sesi",
            width=124,
            height=36,
            corner_radius=10,
            font=font(13, "bold"),
            fg_color=theme.COLORS["primary"],
            hover_color=theme.COLORS["primary_hover"],
            command=self.start_study,
        ).grid(row=0, column=1, padx=(8, 0))

        self.session_frame = ctk.CTkFrame(self, fg_color="transparent")
        self.session_frame.grid(
            row=3, column=0, sticky="nsew", padx=24, pady=(4, 16)
        )

        self.ctx.callbacks["start_study"] = self.start_study
        self._bind_keys()
        self.refresh()

    def on_show(self) -> None:
        self.refresh()

    def _bind_keys(self) -> None:
        app = self.ctx.app
        app.bind("<space>", self._on_space)
        for rating in (1, 2, 3, 4):
            app.bind(f"<Key-{rating}>", self._rating_handler(rating))
        app.bind("<Escape>", self._on_escape)

    def _typing(self) -> bool:
        focus = self.ctx.app.focus_get()
        if focus is None:
            return False
        return focus.winfo_class() in {"Entry", "Text", "TEntry", "Spinbox"}

    def _interactive(self) -> bool:
        return (
            self.ctx.app.current_key == "study"
            and self.ctx.state.study.active
            and not self._typing()
        )

    def _on_space(self, _event=None):
        if self._interactive():
            self.reveal_answer()
            return "break"
        return None

    def _on_escape(self, _event=None):
        if self._interactive():
            self.stop_study()
            return "break"
        return None

    def _rating_handler(self, rating: int):
        def handler(_event=None):
            if self._interactive() and self.ctx.state.study.revealed:
                self.rate_card(rating)
                return "break"
            return None

        return handler

    def refresh(self) -> None:
        self._sync_menu()
        self._render_session()

    def _sync_menu(self) -> None:
        decks = self.ctx.actions.list_decks()
        self._deck_by_name = {deck.name: deck.id for deck in decks}
        names = [deck.name for deck in decks]
        values = names or ["(belum ada)"]
        self._syncing = True
        try:
            self.deck_menu.configure(values=values)
            current = self.ctx.state.study_deck_id
            current_name = next(
                (name for name, deck_id in self._deck_by_name.items() if deck_id == current),
                None,
            )
            if current_name is None:
                current_name = names[0] if names else "(belum ada)"
                self.ctx.state.study_deck_id = self._deck_by_name.get(current_name)
            self.deck_menu.set(current_name)
        finally:
            self._syncing = False

    def _set_deck(self, name: str) -> None:
        if self._syncing:
            return
        self.ctx.state.study_deck_id = self._deck_by_name.get(name)
        self.ctx.state.study.reset()
        self._render_session()

    def start_study(self) -> None:
        deck_id = self.ctx.state.study_deck_id
        if not deck_id:
            self.ctx.notify("Pilih dek terlebih dahulu.", "warning")
            return
        try:
            deck = self.ctx.actions.get_deck(deck_id)
        except ValueError as error:
            self.ctx.notify(str(error), "error")
            return
        session = self.ctx.state.study
        session.reset()
        due_cards = self.ctx.actions.due_cards(deck)
        if not due_cards:
            self.ctx.notify("Tidak ada kartu yang jatuh tempo.", "success")
            self._render_session()
            return
        session.deck_id = deck_id
        session.cards = due_cards
        self._render_session()

    def reveal_answer(self) -> None:
        session = self.ctx.state.study
        if session.current() is None or session.revealed:
            return
        session.revealed = True
        self._render_session()

    def rate_card(self, rating: int) -> None:
        session = self.ctx.state.study
        card = session.current()
        deck_id = self.ctx.state.study_deck_id
        if card is None or not deck_id or not session.revealed:
            return
        try:
            self.ctx.actions.review_card(deck_id, card.id, rating)
        except ValueError as error:
            self.ctx.notify(str(error), "error")
            return
        session.ratings.append(rating)
        session.index += 1
        session.revealed = False
        if session.index >= len(session.cards):
            session.finished = True
        self._render_session()
        self.ctx.refresh("decks")

    def stop_study(self) -> None:
        self.ctx.state.study.reset()
        self.ctx.notify("Sesi dihentikan. Penilaian sebelumnya tetap tersimpan.")
        self._render_session()

    def _frame_width(self) -> int:
        width = self.session_frame.winfo_width()
        if width <= 1:
            width = self.ctx.app.winfo_width() - 224 - 48
        return max(380, width)

    def _render_session(self) -> None:
        clear_children(self.session_frame)
        session = self.ctx.state.study
        deck_id = self.ctx.state.study_deck_id

        if not deck_id:
            self._centered_message(
                "Belum ada dek",
                "Buat dek terlebih dahulu di halaman Dek untuk memulai sesi.",
            )
            return

        if session.finished:
            self._render_summary()
            return

        if not session.cards:
            deck_name = self._deck_name(deck_id)
            self._centered_message(
                "Siap untuk belajar?",
                f"Dek {deck_name} siap. Sesi hanya menampilkan kartu yang jatuh tempo.",
                button_text="Mulai sesi belajar",
                button_command=self.start_study,
                width=520,
            )
            return

        card = session.current()
        if card is None:
            session.finished = True
            self._render_summary()
            return

        total = len(session.cards)

        meta = ctk.CTkFrame(self.session_frame, fg_color="transparent")
        meta.pack(fill="x", pady=(0, 6))
        ctk.CTkLabel(
            meta,
            text=f"Kartu {session.index + 1} dari {total}",
            font=font(12, "bold"),
            text_color=theme.COLORS["text"],
        ).pack(side="left")
        ctk.CTkLabel(
            meta,
            text=self._deck_name(deck_id),
            font=font(12),
            text_color=theme.COLORS["muted"],
        ).pack(side="left", padx=(8, 0))
        ctk.CTkButton(
            meta,
            text="Akhiri sesi",
            width=104,
            height=30,
            corner_radius=8,
            font=font(12),
            fg_color="transparent",
            hover_color=theme.COLORS["panel_alt"],
            text_color=theme.COLORS["muted"],
            border_width=1,
            border_color=theme.COLORS["border"],
            command=self.stop_study,
        ).pack(side="right")

        bar = ctk.CTkProgressBar(
            self.session_frame,
            height=6,
            corner_radius=4,
            progress_color=theme.COLORS["primary"],
            fg_color=theme.COLORS["panel_alt"],
        )
        bar.pack(fill="x", pady=(0, 12))
        bar.set(session.index / total if total else 0)

        width = min(760, self._frame_width() - 16)
        front_h = text_height(card.front, 18, max_lines=4)
        content_h = 32 + 14 + 4 + front_h
        if session.revealed:
            content_h += 21 + 14 + 4 + text_height(card.back, 14, max_lines=4)
        else:
            content_h += 42
        hero_h = max(220, content_h + 28)

        stage = ctk.CTkFrame(self.session_frame, fg_color="transparent")
        stage.place(relx=0.5, rely=0.5, anchor="center")

        hero = ctk.CTkFrame(
            stage,
            width=width,
            height=hero_h,
            fg_color=theme.COLORS["panel"],
            corner_radius=18,
            border_width=1,
            border_color=theme.COLORS["border"],
        )
        hero.pack()
        hero.pack_propagate(False)

        inner = ctk.CTkFrame(hero, fg_color="transparent")
        inner.pack(fill="both", expand=True, padx=22, pady=16)

        ctk.CTkLabel(
            inner,
            text="SISI DEPAN",
            font=font(10, "bold"),
            text_color=theme.COLORS["muted"],
            anchor="w",
        ).pack(fill="x")
        card_text(inner, card.front, size=18, max_lines=4, fg="panel_alt").pack(
            fill="x", pady=(4, 0)
        )

        if session.revealed:
            divider(inner, pady=(12, 8))
            ctk.CTkLabel(
                inner,
                text="SISI BELAKANG",
                font=font(10, "bold"),
                text_color=theme.COLORS["muted"],
                anchor="w",
            ).pack(fill="x")
            card_text(inner, card.back, size=14, max_lines=4, fg="panel_alt").pack(
                fill="x", pady=(4, 0)
            )
        else:
            ctk.CTkLabel(
                inner,
                text="Coba ingat jawabannya sebelum membuka.",
                font=font(12),
                text_color=theme.COLORS["muted"],
            ).pack(side="bottom", anchor="w")

        actions = ctk.CTkFrame(stage, fg_color="transparent")
        actions.pack(fill="x", pady=(16, 0))
        if session.revealed:
            ctk.CTkLabel(
                actions,
                text="Bagaimana ingatan Anda?",
                font=font(12, "bold"),
                text_color=theme.COLORS["muted"],
            ).pack(anchor="center", pady=(0, 8))
            ratings = ctk.CTkFrame(actions, fg_color="transparent")
            ratings.pack(anchor="center")
            for rating, label, key, color, hover in _RATINGS:
                ctk.CTkButton(
                    ratings,
                    text=f"{key}  {label}",
                    width=142,
                    height=42,
                    corner_radius=10,
                    font=font(13, "bold"),
                    fg_color=color,
                    hover_color=hover,
                    text_color=("#ffffff", "#ffffff"),
                    command=lambda value=rating: self.rate_card(value),
                ).pack(side="left", padx=4)
            ctk.CTkLabel(
                actions,
                text="Tekan 1\u20134 untuk menilai  \u00b7  Esc untuk mengakhiri",
                font=font(11),
                text_color=theme.COLORS["muted"],
            ).pack(anchor="center", pady=(8, 0))
        else:
            ctk.CTkButton(
                actions,
                text="Lihat jawaban",
                width=300,
                height=44,
                corner_radius=11,
                font=font(14, "bold"),
                fg_color=theme.COLORS["primary"],
                hover_color=theme.COLORS["primary_hover"],
                command=self.reveal_answer,
            ).pack(anchor="center")
            ctk.CTkLabel(
                actions,
                text="Tekan Spasi untuk membuka jawaban",
                font=font(11),
                text_color=theme.COLORS["muted"],
            ).pack(anchor="center", pady=(8, 0))

    def _deck_name(self, deck_id: str | None) -> str:
        if not deck_id:
            return ""
        try:
            return self.ctx.actions.get_deck(deck_id).name
        except ValueError:
            return ""

    def _centered_message(
        self,
        title: str,
        subtitle: str,
        *,
        button_text: str | None = None,
        button_command=None,
        width: int = 480,
    ) -> None:
        wrap = ctk.CTkFrame(self.session_frame, fg_color="transparent")
        wrap.pack(fill="both", expand=True)
        panel = ctk.CTkFrame(
            wrap,
            width=width,
            height=230,
            fg_color=theme.COLORS["panel"],
            corner_radius=18,
            border_width=1,
            border_color=theme.COLORS["border"],
        )
        panel.place(relx=0.5, rely=0.5, anchor="center")
        panel.pack_propagate(False)
        inner = ctk.CTkFrame(panel, fg_color="transparent")
        inner.place(relx=0.5, rely=0.5, anchor="center")
        ctk.CTkLabel(
            inner,
            text=title,
            font=font(19, "bold"),
            text_color=theme.COLORS["text"],
        ).pack(pady=(0, 6))
        ctk.CTkLabel(
            inner,
            text=subtitle,
            font=font(13),
            text_color=theme.COLORS["muted"],
            wraplength=width - 60,
            justify="center",
        ).pack(pady=(0, 16))
        if button_text:
            ctk.CTkButton(
                inner,
                text=button_text,
                width=210,
                height=40,
                corner_radius=10,
                font=font(14, "bold"),
                fg_color=theme.COLORS["primary"],
                hover_color=theme.COLORS["primary_hover"],
                command=button_command,
            ).pack()

    def _render_summary(self) -> None:
        session = self.ctx.state.study
        counts = {rating: session.ratings.count(rating) for rating in _RATING_LABELS}

        wrap = ctk.CTkFrame(self.session_frame, fg_color="transparent")
        wrap.pack(fill="both", expand=True)
        panel = ctk.CTkFrame(
            wrap,
            width=min(660, self._frame_width() - 16),
            height=330,
            fg_color=theme.COLORS["panel"],
            corner_radius=18,
            border_width=1,
            border_color=theme.COLORS["border"],
        )
        panel.place(relx=0.5, rely=0.5, anchor="center")
        panel.pack_propagate(False)
        inner = ctk.CTkFrame(panel, fg_color="transparent")
        inner.place(relx=0.5, rely=0.5, anchor="center")

        ctk.CTkLabel(
            inner,
            text="Sesi belajar selesai",
            font=font(20, "bold"),
            text_color=theme.COLORS["success"],
        ).pack(pady=(0, 2))
        ctk.CTkLabel(
            inner,
            text=f"{len(session.ratings)} kartu ditinjau. Kemajuan sudah disimpan.",
            font=font(13),
            text_color=theme.COLORS["muted"],
        ).pack(pady=(0, 16))

        metrics = ctk.CTkFrame(inner, fg_color="transparent")
        metrics.pack(pady=(0, 18))
        for rating, label, _, color, _ in _RATINGS:
            cell = ctk.CTkFrame(
                metrics, fg_color=theme.COLORS["panel_alt"], corner_radius=12
            )
            cell.pack(side="left", padx=4)
            ctk.CTkLabel(
                cell,
                text=str(counts[rating]),
                font=font(22, "bold"),
                text_color=color,
            ).pack(padx=20, pady=(8, 0))
            ctk.CTkLabel(
                cell,
                text=label,
                font=font(10),
                text_color=theme.COLORS["muted"],
            ).pack(padx=20, pady=(0, 8))

        buttons = ctk.CTkFrame(inner, fg_color="transparent")
        buttons.pack()
        ctk.CTkButton(
            buttons,
            text="Mulai sesi baru",
            height=40,
            corner_radius=10,
            font=font(13, "bold"),
            fg_color=theme.COLORS["primary"],
            hover_color=theme.COLORS["primary_hover"],
            command=self.start_study,
        ).pack(side="left", padx=4)
        ctk.CTkButton(
            buttons,
            text="Kembali ke dek",
            height=40,
            corner_radius=10,
            font=font(13),
            fg_color=theme.COLORS["panel_alt"],
            hover_color=theme.COLORS["border"],
            text_color=theme.COLORS["text"],
            command=lambda: self.ctx.app.show_view("decks"),
        ).pack(side="left", padx=4)
