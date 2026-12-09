from datetime import datetime, timezone

import customtkinter as ctk

from src.models import Card
from src.ui.desktop import theme
from src.ui.desktop.common import (
    card_text,
    clear_children,
    confirm,
    empty_state,
    font,
    status_pill,
    truncate,
)
from src.utils.helpers import parse_utc

_PAGE_SIZE = 20


def _status_key(card: Card, now: datetime) -> str:
    if card.stats.repetitions == 0 and card.stats.lapses == 0:
        return "new"
    if parse_utc(card.stats.next_review) <= now:
        return "due"
    if card.stats.interval_days >= 21:
        return "mastered"
    return "learning"


class CardsView(ctk.CTkFrame):
    def __init__(self, master, ctx) -> None:
        super().__init__(master, fg_color="transparent")
        self.ctx = ctx
        self._syncing = False
        self._search_job = None
        self._deck_by_name: dict[str, str] = {}

        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(4, weight=1)

        header = ctk.CTkFrame(self, fg_color="transparent")
        header.grid(row=0, column=0, sticky="ew", padx=24, pady=(20, 8))
        ctk.CTkLabel(
            header,
            text="Kelola kartu",
            font=font(26, "bold"),
            text_color=theme.COLORS["text"],
        ).pack(anchor="w")
        ctk.CTkLabel(
            header,
            text="Tambahkan, cari, dan rapikan kartu di setiap dek.",
            font=font(13),
            text_color=theme.COLORS["muted"],
        ).pack(anchor="w")

        self._build_add_panel()
        self._build_toolbar()

        self.result_label = ctk.CTkLabel(
            self,
            text="",
            font=font(12),
            text_color=theme.COLORS["muted"],
            anchor="w",
        )
        self.result_label.grid(row=3, column=0, sticky="ew", padx=32, pady=(4, 0))

        self.list_scroll = ctk.CTkScrollableFrame(self, fg_color="transparent")
        self.list_scroll.grid(
            row=4, column=0, sticky="nsew", padx=16, pady=(4, 4)
        )
        self.list_frame = ctk.CTkFrame(self.list_scroll, fg_color="transparent")
        self.list_frame.pack(fill="x", expand=True)
        self.list_frame.grid_columnconfigure(0, weight=1)

        self.pager = ctk.CTkFrame(self, fg_color="transparent")
        self.pager.grid(row=5, column=0, sticky="ew", padx=24, pady=(4, 16))

        self.refresh()

    def on_show(self) -> None:
        self.refresh()

    def _build_add_panel(self) -> None:
        panel = ctk.CTkFrame(self, fg_color=theme.COLORS["panel"], corner_radius=14)
        panel.grid(row=1, column=0, sticky="ew", padx=24, pady=8)
        panel.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(
            panel,
            text="Tambahkan kartu",
            font=font(15, "bold"),
            text_color=theme.COLORS["text"],
            anchor="w",
        ).grid(row=0, column=0, columnspan=2, sticky="ew", padx=16, pady=(12, 4))

        self.add_menu = ctk.CTkOptionMenu(
            panel,
            values=["(belum ada)"],
            height=34,
            corner_radius=10,
            font=font(13),
            fg_color=theme.COLORS["panel_alt"],
            button_color=theme.COLORS["panel_alt"],
            button_hover_color=theme.COLORS["border"],
            text_color=theme.COLORS["text"],
            dropdown_fg_color=theme.COLORS["panel"],
            command=self._on_add_deck,
        )
        self.add_menu.grid(row=1, column=0, columnspan=2, sticky="ew", padx=16, pady=4)

        ctk.CTkLabel(
            panel,
            text="Sisi depan",
            font=font(12, "bold"),
            text_color=theme.COLORS["muted"],
            anchor="w",
        ).grid(row=2, column=0, columnspan=2, sticky="ew", padx=16, pady=(6, 0))
        self.front_box = ctk.CTkTextbox(
            panel,
            height=54,
            corner_radius=10,
            font=font(13),
            fg_color=theme.COLORS["panel_alt"],
            border_color=theme.COLORS["border"],
            border_width=1,
        )
        self.front_box.grid(
            row=3, column=0, columnspan=2, sticky="ew", padx=16, pady=(2, 4)
        )

        ctk.CTkLabel(
            panel,
            text="Sisi belakang",
            font=font(12, "bold"),
            text_color=theme.COLORS["muted"],
            anchor="w",
        ).grid(row=4, column=0, columnspan=2, sticky="ew", padx=16, pady=(2, 0))
        self.back_box = ctk.CTkTextbox(
            panel,
            height=54,
            corner_radius=10,
            font=font(13),
            fg_color=theme.COLORS["panel_alt"],
            border_color=theme.COLORS["border"],
            border_width=1,
        )
        self.back_box.grid(
            row=5, column=0, columnspan=2, sticky="ew", padx=16, pady=(2, 4)
        )

        ctk.CTkButton(
            panel,
            text="Tambahkan kartu",
            height=36,
            corner_radius=10,
            font=font(13, "bold"),
            fg_color=theme.COLORS["primary"],
            hover_color=theme.COLORS["primary_hover"],
            command=self._add_card,
        ).grid(row=6, column=0, sticky="w", padx=16, pady=(4, 14))

    def _build_toolbar(self) -> None:
        bar = ctk.CTkFrame(self, fg_color="transparent")
        bar.grid(row=2, column=0, sticky="ew", padx=24, pady=(4, 0))
        bar.grid_columnconfigure(0, weight=1)

        self.card_menu = ctk.CTkOptionMenu(
            bar,
            values=["(belum ada)"],
            height=34,
            corner_radius=10,
            font=font(13),
            fg_color=theme.COLORS["panel_alt"],
            button_color=theme.COLORS["panel_alt"],
            button_hover_color=theme.COLORS["border"],
            text_color=theme.COLORS["text"],
            dropdown_fg_color=theme.COLORS["panel"],
            command=self._on_card_deck,
        )
        self.card_menu.grid(row=0, column=0, sticky="w")

        self.search_entry = ctk.CTkEntry(
            bar,
            placeholder_text="Cari di sisi depan atau belakang",
            width=260,
            height=34,
            corner_radius=10,
            font=font(13),
            fg_color=theme.COLORS["panel_alt"],
            border_color=theme.COLORS["border"],
        )
        if self.ctx.state.search:
            self.search_entry.insert(0, self.ctx.state.search)
        self.search_entry.bind("<KeyRelease>", lambda _event: self._schedule_search())
        self.search_entry.grid(row=0, column=1, sticky="ew", padx=8)

        self.due_switch = ctk.CTkSwitch(
            bar,
            text="Jatuh tempo saja",
            font=font(13),
            progress_color=theme.COLORS["primary"],
            command=self._on_due,
        )
        self.due_switch.grid(row=0, column=2, sticky="e", padx=(4, 0))
        if self.ctx.state.due_only:
            self.due_switch.select()
        bar.grid_columnconfigure(1, weight=1)

    def _schedule_search(self) -> None:
        if self._search_job is not None:
            self.after_cancel(self._search_job)
        self._search_job = self.after(250, self._apply_search)

    def _apply_search(self) -> None:
        self._search_job = None
        self.ctx.state.search = self.search_entry.get()
        self.ctx.state.card_page = 0
        self._render_list()

    def refresh(self) -> None:
        self._sync_menus()
        self._render_list()

    def _sync_menus(self) -> None:
        decks = self.ctx.actions.list_decks()
        self._deck_by_name = {deck.name: deck.id for deck in decks}
        names = [deck.name for deck in decks]
        values = names or ["(belum ada)"]
        self._syncing = True
        try:
            for menu, attr in (
                (self.add_menu, "add_deck_id"),
                (self.card_menu, "card_deck_id"),
            ):
                menu.configure(values=values)
                current = getattr(self.ctx.state, attr)
                current_name = next(
                    (name for name, deck_id in self._deck_by_name.items() if deck_id == current),
                    None,
                )
                if current_name is None:
                    current_name = names[0] if names else "(belum ada)"
                    setattr(self.ctx.state, attr, self._deck_by_name.get(current_name))
                menu.set(current_name)
        finally:
            self._syncing = False

    def _on_add_deck(self, name: str) -> None:
        if self._syncing:
            return
        self.ctx.state.add_deck_id = self._deck_by_name.get(name)

    def _on_card_deck(self, name: str) -> None:
        if self._syncing:
            return
        self.ctx.state.card_deck_id = self._deck_by_name.get(name)
        self.ctx.state.card_page = 0
        self._render_list()

    def _on_due(self) -> None:
        self.ctx.state.due_only = bool(self.due_switch.get())
        self.ctx.state.card_page = 0
        self._render_list()

    def _add_card(self) -> None:
        deck_id = self.ctx.state.add_deck_id
        if not deck_id:
            self.ctx.notify("Pilih dek tujuan terlebih dahulu.", "warning")
            return
        front = self.front_box.get("1.0", "end-1c")
        back = self.back_box.get("1.0", "end-1c")
        try:
            self.ctx.actions.add_card(deck_id, front, back)
        except ValueError as error:
            self.ctx.notify(str(error), "error")
            return
        self.front_box.delete("1.0", "end")
        self.back_box.delete("1.0", "end")
        self.ctx.notify("Kartu berhasil ditambahkan.", "success")
        self.ctx.refresh("cards", "decks")

    def _delete_card(self, deck_id: str, card_id: str) -> None:
        try:
            self.ctx.actions.delete_card(deck_id, card_id)
        except ValueError as error:
            self.ctx.notify(str(error), "error")
            return
        self.ctx.notify("Kartu berhasil dihapus.", "success")
        self.ctx.refresh("cards", "decks")

    def _show_details(self, card: Card) -> None:
        dialog = ctk.CTkToplevel(self)
        dialog.title("Detail kartu")
        dialog.geometry("600x620")
        dialog.transient(self)
        dialog.configure(fg_color=theme.COLORS["bg"])

        body = ctk.CTkFrame(dialog, fg_color="transparent")
        body.pack(fill="both", expand=True, padx=18, pady=18)
        ctk.CTkLabel(
            body,
            text="SISI DEPAN",
            font=font(10, "bold"),
            text_color=theme.COLORS["muted"],
            anchor="w",
        ).pack(fill="x")
        card_text(body, card.front, size=15, max_lines=5, fg="panel_alt").pack(
            fill="x", pady=(4, 10)
        )
        ctk.CTkLabel(
            body,
            text="SISI BELAKANG",
            font=font(10, "bold"),
            text_color=theme.COLORS["muted"],
            anchor="w",
        ).pack(fill="x")
        card_text(body, card.back, size=13, max_lines=5, fg="panel_alt").pack(
            fill="x", pady=(4, 10)
        )
        ctk.CTkLabel(
            body,
            text=(
                f"Pengulangan: {card.stats.repetitions}  \u00b7  "
                f"Interval: {card.stats.interval_days} hari  \u00b7  "
                f"Faktor kemudahan: {card.stats.ease_factor:.2f}  \u00b7  "
                f"Jumlah lupa: {card.stats.lapses}"
            ),
            font=font(11),
            text_color=theme.COLORS["muted"],
            anchor="w",
        ).pack(fill="x", pady=(8, 0))
        ctk.CTkButton(
            body,
            text="Tutup",
            height=36,
            corner_radius=10,
            font=font(13, "bold"),
            fg_color=theme.COLORS["panel_alt"],
            hover_color=theme.COLORS["border"],
            text_color=theme.COLORS["text"],
            command=dialog.destroy,
        ).pack(side="bottom", anchor="e", pady=(12, 0))

        dialog.after(50, dialog.lift)

    def _render_list(self) -> None:
        clear_children(self.list_frame)
        clear_children(self.pager)

        deck_id = self.ctx.state.card_deck_id
        if not deck_id:
            self.result_label.configure(text="")
            empty_state(
                self.list_frame, "Buat atau pilih dek terlebih dahulu."
            )
            return
        try:
            deck = self.ctx.actions.get_deck(deck_id)
        except ValueError as error:
            empty_state(self.list_frame, str(error))
            return

        now = datetime.now(timezone.utc)
        query = (self.ctx.state.search or "").strip().casefold()
        filtered = [
            card
            for card in deck.cards
            if (
                not query
                or query in card.front.casefold()
                or query in card.back.casefold()
            )
            and (
                not self.ctx.state.due_only
                or parse_utc(card.stats.next_review) <= now
            )
        ]

        max_page = max(0, (len(filtered) - 1) // _PAGE_SIZE)
        page = min(max(0, self.ctx.state.card_page), max_page)
        self.ctx.state.card_page = page
        visible = filtered[page * _PAGE_SIZE : (page + 1) * _PAGE_SIZE]

        self.result_label.configure(
            text=f"{len(filtered)} hasil \u00b7 halaman {page + 1}/{max_page + 1}"
        )

        if not filtered:
            empty_state(
                self.list_frame,
                "Tidak ada kartu yang cocok dengan pencarian/filter.",
            )
            return

        for card in visible:
            self._card_row(deck.id, card, now)

        ctk.CTkButton(
            self.pager,
            text="Sebelumnya",
            width=110,
            height=34,
            corner_radius=10,
            font=font(13),
            fg_color=theme.COLORS["panel_alt"],
            hover_color=theme.COLORS["border"],
            text_color=theme.COLORS["text"],
            state="normal" if page > 0 else "disabled",
            command=lambda: self._change_page(-1),
        ).pack(side="left")
        ctk.CTkLabel(
            self.pager,
            text=f"{page + 1} / {max_page + 1}",
            font=font(13),
            text_color=theme.COLORS["muted"],
        ).pack(side="left", expand=True)
        ctk.CTkButton(
            self.pager,
            text="Berikutnya",
            width=110,
            height=34,
            corner_radius=10,
            font=font(13),
            fg_color=theme.COLORS["panel_alt"],
            hover_color=theme.COLORS["border"],
            text_color=theme.COLORS["text"],
            state="normal" if page < max_page else "disabled",
            command=lambda: self._change_page(1),
        ).pack(side="right")

    def _card_row(self, deck_id: str, card: Card, now: datetime) -> None:
        row = ctk.CTkFrame(
            self.list_frame,
            fg_color=theme.COLORS["panel"],
            corner_radius=12,
            border_width=1,
            border_color=theme.COLORS["border"],
        )
        row.pack(fill="x", padx=8, pady=5)
        row.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(
            row,
            text=truncate(card.front, 150),
            font=font(14),
            text_color=theme.COLORS["text"],
            anchor="w",
            justify="left",
            wraplength=520,
        ).grid(row=0, column=0, sticky="ew", padx=14, pady=(10, 2))
        meta = ctk.CTkFrame(row, fg_color="transparent")
        meta.grid(row=1, column=0, sticky="ew", padx=14, pady=(2, 10))
        status_pill(meta, _status_key(card, now)).pack(side="left")
        ctk.CTkLabel(
            meta,
            text=f"interval {card.stats.interval_days} hari",
            font=font(11),
            text_color=theme.COLORS["muted"],
        ).pack(side="left", padx=(8, 0))

        buttons = ctk.CTkFrame(row, fg_color="transparent")
        buttons.grid(row=0, column=1, rowspan=2, sticky="e", padx=10)
        ctk.CTkButton(
            buttons,
            text="Detail",
            width=70,
            height=30,
            corner_radius=8,
            font=font(12),
            fg_color=theme.COLORS["panel_alt"],
            hover_color=theme.COLORS["border"],
            text_color=theme.COLORS["text"],
            command=lambda item=card: self._show_details(item),
        ).pack(side="left", padx=(0, 6))
        ctk.CTkButton(
            buttons,
            text="Hapus",
            width=70,
            height=30,
            corner_radius=8,
            font=font(12),
            fg_color="transparent",
            hover_color=theme.COLORS["panel_alt"],
            text_color=theme.COLORS["danger"],
            border_width=1,
            border_color=theme.COLORS["border"],
            command=lambda item=card: confirm(
                self,
                "Hapus kartu yang dipilih?",
                lambda: self._delete_card(deck_id, item.id),
            ),
        ).pack(side="left")

    def _change_page(self, offset: int) -> None:
        self.ctx.state.card_page += offset
        self._render_list()
