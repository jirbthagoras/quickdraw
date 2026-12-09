import customtkinter as ctk

from src.models import Deck
from src.services.study_service import DeckStats
from src.ui.desktop import theme
from src.ui.desktop.common import (
    clear_children,
    confirm,
    empty_state,
    font,
    metric,
    status_pill,
)


class DecksView(ctk.CTkFrame):
    def __init__(self, master, ctx) -> None:
        super().__init__(master, fg_color="transparent")
        self.ctx = ctx
        self._columns = 2
        self._resize_job = None
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(3, weight=1)

        header = ctk.CTkFrame(self, fg_color="transparent")
        header.grid(row=0, column=0, sticky="ew", padx=24, pady=(20, 8))
        ctk.CTkLabel(
            header,
            text="Dek belajar",
            font=font(26, "bold"),
            text_color=theme.COLORS["text"],
        ).pack(anchor="w")
        ctk.CTkLabel(
            header,
            text="Ringkasan kemajuan dan statistik semua dek.",
            font=font(13),
            text_color=theme.COLORS["muted"],
        ).pack(anchor="w")

        create_panel = ctk.CTkFrame(
            self, fg_color=theme.COLORS["panel"], corner_radius=14
        )
        create_panel.grid(row=1, column=0, sticky="ew", padx=24, pady=8)
        create_panel.grid_columnconfigure(0, weight=1)
        self.name_entry = ctk.CTkEntry(
            create_panel,
            placeholder_text="Nama dek baru, mis. Biologi kelas 11",
            height=38,
            corner_radius=10,
            font=font(14),
            fg_color=theme.COLORS["panel_alt"],
            border_color=theme.COLORS["border"],
        )
        self.name_entry.grid(row=0, column=0, sticky="ew", padx=(14, 8), pady=14)
        self.name_entry.bind("<Return>", lambda _event: self._create_deck())
        ctk.CTkButton(
            create_panel,
            text="Buat dek",
            width=120,
            height=38,
            corner_radius=10,
            font=font(14, "bold"),
            fg_color=theme.COLORS["primary"],
            hover_color=theme.COLORS["primary_hover"],
            command=self._create_deck,
        ).grid(row=0, column=1, padx=(0, 14), pady=14)

        self.totals = ctk.CTkFrame(self, fg_color="transparent")
        self.totals.grid(row=2, column=0, sticky="ew", padx=20, pady=(4, 0))
        for column in range(4):
            self.totals.grid_columnconfigure(column, weight=1)

        self.deck_scroll = ctk.CTkScrollableFrame(self, fg_color="transparent")
        self.deck_scroll.grid(
            row=3, column=0, sticky="nsew", padx=16, pady=(4, 16)
        )
        self.deck_container = ctk.CTkFrame(self.deck_scroll, fg_color="transparent")
        self.deck_container.pack(fill="x", expand=True)
        self.deck_container.grid_columnconfigure(0, weight=1)
        self.deck_container.grid_columnconfigure(1, weight=1)

        self.bind("<Configure>", self._on_configure)
        self.refresh()

    def on_show(self) -> None:
        self.refresh()

    def _target_columns(self) -> int:
        width = self.winfo_width()
        if width <= 1:
            width = self.ctx.app.winfo_width() - 224
        return 2 if width >= 720 else 1

    def _on_configure(self, event) -> None:
        if event.widget is not self:
            return
        if self._resize_job is not None:
            self.after_cancel(self._resize_job)
        self._resize_job = self.after(150, self._maybe_reflow)

    def _maybe_reflow(self) -> None:
        self._resize_job = None
        if self._target_columns() != self._columns:
            self._render_decks()

    def refresh(self) -> None:
        self._render_totals()
        self._render_decks()
        self.after(300, self._force_layout)

    def _force_layout(self) -> None:
        if self._target_columns() != self._columns:
            self._render_decks()

    def _create_deck(self) -> None:
        name = self.name_entry.get().strip()
        try:
            deck = self.ctx.actions.create_deck(name)
        except ValueError as error:
            self.ctx.notify(str(error), "error")
            return
        self.name_entry.delete(0, "end")
        self.ctx.notify(f'Dek "{deck.name}" berhasil dibuat.', "success")
        self.ctx.refresh("decks", "cards", "study")

    def _delete_deck(self, deck_id: str) -> None:
        if not self.ctx.actions.delete_deck(deck_id):
            self.ctx.notify("Dek tidak ditemukan.", "error")
            return
        state = self.ctx.state
        if state.card_deck_id == deck_id:
            state.card_deck_id = None
            state.card_page = 0
        if state.study_deck_id == deck_id:
            state.study_deck_id = None
            state.study.reset()
        self.ctx.notify("Dek berhasil dihapus.", "success")
        self.ctx.refresh("decks", "cards", "study")

    def _render_totals(self) -> None:
        clear_children(self.totals)
        summaries = [
            (deck, self.ctx.actions.deck_stats(deck))
            for deck in self.ctx.actions.list_decks()
        ]
        total_cards = sum(stats.total_cards for _, stats in summaries)
        due = sum(stats.due_today for _, stats in summaries)
        mastered = sum(stats.mastered_cards for _, stats in summaries)
        for column, (label, value) in enumerate(
            (
                ("Dek", len(summaries)),
                ("Kartu", total_cards),
                ("Jatuh tempo", due),
                ("Dikuasai", mastered),
            )
        ):
            metric(self.totals, label, value, row=0, column=column)

    def _render_decks(self) -> None:
        clear_children(self.deck_container)
        decks = self.ctx.actions.list_decks()
        if not decks:
            empty_state(
                self.deck_container,
                "Belum ada dek. Buat dek baru untuk mulai belajar.",
            )
            return
        columns = self._target_columns()
        self._columns = columns
        for index, deck in enumerate(decks):
            card = self._deck_card(deck, self.ctx.actions.deck_stats(deck))
            card.grid(
                row=index // columns,
                column=index % columns,
                sticky="nsew",
                padx=8,
                pady=8,
            )
        for column in range(columns):
            self.deck_container.grid_columnconfigure(column, weight=1)

    def _deck_card(self, deck: Deck, stats: DeckStats) -> ctk.CTkFrame:
        card = ctk.CTkFrame(
            self.deck_container,
            fg_color=theme.COLORS["panel"],
            corner_radius=16,
            border_width=1,
            border_color=theme.COLORS["border"],
        )

        head = ctk.CTkFrame(card, fg_color="transparent")
        head.pack(fill="x", padx=16, pady=(14, 4))
        head.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(
            head,
            text=deck.name,
            font=font(17, "bold"),
            text_color=theme.COLORS["text"],
            anchor="w",
        ).grid(row=0, column=0, sticky="ew")
        sub = ctk.CTkFrame(head, fg_color="transparent")
        sub.grid(row=1, column=0, sticky="w", pady=(2, 0))
        ctk.CTkLabel(
            sub,
            text=f"{stats.total_cards} kartu",
            font=font(11),
            text_color=theme.COLORS["muted"],
        ).pack(side="left")
        if stats.due_today:
            pill = status_pill(sub, "due", f"{stats.due_today} jatuh tempo")
        else:
            pill = status_pill(sub, "mastered", "Tidak ada jatuh tempo")
        pill.pack(side="left", padx=(8, 0))

        actions = ctk.CTkFrame(head, fg_color="transparent")
        actions.grid(row=0, column=1, rowspan=2, sticky="e")
        ctk.CTkButton(
            actions,
            text="Lihat",
            width=64,
            height=28,
            corner_radius=8,
            font=font(12),
            fg_color=theme.COLORS["panel_alt"],
            hover_color=theme.COLORS["border"],
            text_color=theme.COLORS["text"],
            command=lambda deck_id=deck.id: self.ctx.open_cards(deck_id),
        ).pack(side="left", padx=(0, 6))
        ctk.CTkButton(
            actions,
            text="Hapus",
            width=64,
            height=28,
            corner_radius=8,
            font=font(12),
            fg_color="transparent",
            hover_color=theme.COLORS["panel_alt"],
            text_color=theme.COLORS["danger"],
            border_width=1,
            border_color=theme.COLORS["border"],
            command=lambda deck_id=deck.id, name=deck.name: confirm(
                self,
                f"Hapus dek {name!r} beserta semua kartunya?",
                lambda: self._delete_deck(deck_id),
            ),
        ).pack(side="left")

        metrics = ctk.CTkFrame(card, fg_color="transparent")
        metrics.pack(fill="x", padx=12, pady=4)
        for column in range(3):
            metrics.grid_columnconfigure(column, weight=1)
        for column, (label, value) in enumerate(
            (
                ("Baru", stats.new_cards),
                ("Dikuasai", stats.mastered_cards),
                ("Total lupa", stats.total_lapses),
            )
        ):
            cell = ctk.CTkFrame(
                metrics, fg_color=theme.COLORS["panel_alt"], corner_radius=10
            )
            cell.grid(row=0, column=column, sticky="nsew", padx=3, pady=3)
            ctk.CTkLabel(
                cell,
                text=str(value),
                font=font(16, "bold"),
                text_color=theme.COLORS["text"],
            ).pack(anchor="w", padx=10, pady=(6, 0))
            ctk.CTkLabel(
                cell,
                text=label,
                font=font(10),
                text_color=theme.COLORS["muted"],
            ).pack(anchor="w", padx=10, pady=(0, 6))

        mastery = (
            stats.mastered_cards / stats.total_cards if stats.total_cards else 0
        )
        mastery_row = ctk.CTkFrame(card, fg_color="transparent")
        mastery_row.pack(fill="x", padx=16, pady=(6, 4))
        ctk.CTkLabel(
            mastery_row,
            text=f"Penguasaan  {mastery:.0%}",
            font=font(11, "bold"),
            text_color=theme.COLORS["muted"],
            width=110,
            anchor="w",
        ).pack(side="left")
        bar = ctk.CTkProgressBar(
            mastery_row,
            height=8,
            corner_radius=6,
            progress_color=theme.COLORS["primary"],
            fg_color=theme.COLORS["panel_alt"],
        )
        bar.pack(side="left", fill="x", expand=True, padx=(8, 0))
        bar.set(mastery)

        ctk.CTkButton(
            card,
            text="Mulai belajar",
            height=38,
            corner_radius=10,
            font=font(14, "bold"),
            fg_color=theme.COLORS["primary"],
            hover_color=theme.COLORS["primary_hover"],
            command=lambda deck_id=deck.id: self.ctx.open_study(deck_id),
        ).pack(fill="x", padx=16, pady=(6, 14))

        return card
