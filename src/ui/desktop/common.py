import re
import tkinter as tk
from collections.abc import Callable

import customtkinter as ctk

from src.services.application_service import QuickdrawActions
from src.ui.desktop import theme

_INLINE = re.compile(r"(\*\*.+?\*\*|`.+?`)")


def font(size: int, weight: str = "normal") -> ctk.CTkFont:
    return theme.font(size, weight)


def clear_children(widget) -> None:
    for child in list(widget.winfo_children()):
        child.destroy()


def plain(text: str) -> str:
    text = re.sub(r"```[^\n]*", "", text)
    text = re.sub(r"\*\*(.+?)\*\*", r"\1", text)
    text = re.sub(r"`(.+?)`", r"\1", text)
    text = re.sub(r"(?m)^#{1,6}\s*", "", text)
    return " ".join(text.split())


def truncate(text: str, limit: int = 160) -> str:
    collapsed = plain(text)
    if len(collapsed) <= limit:
        return collapsed
    return collapsed[: limit - 1].rstrip() + "\u2026"


def deck_map(actions: QuickdrawActions) -> dict[str, str]:
    return {deck.name: deck.id for deck in actions.list_decks()}


def divider(parent, *, padx: int = 0, pady: int = 0) -> None:
    ctk.CTkFrame(parent, height=1, fg_color=theme.COLORS["border"]).pack(
        fill="x", padx=padx, pady=pady
    )


def status_pill(parent, status: str, text: str | None = None) -> ctk.CTkLabel:
    tint, text_color = theme.STATUS_TINTS.get(status, theme.STATUS_TINTS["new"])
    return ctk.CTkLabel(
        parent,
        text=text or theme.STATUS_LABELS.get(status, status),
        fg_color=tint,
        text_color=text_color,
        corner_radius=999,
        height=22,
        font=font(11, "bold"),
        padx=10,
    )


def metric(parent, label: str, value: str | int, row: int = 0, column: int = 0) -> None:
    card = ctk.CTkFrame(parent, fg_color=theme.COLORS["chip"], corner_radius=12)
    card.grid(row=row, column=column, sticky="nsew", padx=4, pady=4)
    ctk.CTkLabel(
        card,
        text=str(value),
        font=font(20, "bold"),
        text_color=theme.COLORS["primary"],
    ).pack(anchor="w", padx=12, pady=(8, 0))
    ctk.CTkLabel(
        card,
        text=label,
        font=font(11),
        text_color=theme.COLORS["muted"],
    ).pack(anchor="w", padx=12, pady=(0, 8))


def empty_state(parent, message: str) -> None:
    frame = ctk.CTkFrame(parent, fg_color=theme.COLORS["panel"], corner_radius=16)
    frame.pack(fill="x", padx=8, pady=8)
    ctk.CTkLabel(
        frame,
        text="Belum ada apa-apa di sini",
        font=font(15, "bold"),
        text_color=theme.COLORS["text"],
        anchor="w",
    ).pack(fill="x", padx=18, pady=(16, 2))
    ctk.CTkLabel(
        frame,
        text=message,
        font=font(13),
        text_color=theme.COLORS["muted"],
        wraplength=640,
        justify="left",
        anchor="w",
    ).pack(fill="x", padx=18, pady=(0, 16))


def text_height(
    text: str, size: int, max_lines: int = 6, min_lines: int = 1
) -> int:
    estimated = text.count("\n") + 1 + len(text) // 70
    lines = max(min_lines, min(estimated, max_lines))
    return lines * int(size * 1.7) + 28


def card_text(
    parent,
    text: str,
    *,
    size: int = 15,
    max_lines: int = 6,
    min_lines: int = 1,
    fg: str = "chip",
) -> ctk.CTkTextbox:
    height = text_height(text, size, max_lines, min_lines)
    estimated = text.count("\n") + 1 + len(text) // 70
    box = ctk.CTkTextbox(
        parent,
        height=height,
        corner_radius=12,
        border_width=0,
        fg_color=theme.COLORS[fg],
        text_color=theme.COLORS["text"],
        font=font(size),
        activate_scrollbars=estimated > max_lines,
        scrollbar_button_color=theme.COLORS["border"],
        scrollbar_button_hover_color=theme.COLORS["muted"],
    )
    inner = box._textbox
    inner.configure(wrap="word", padx=6, pady=2, cursor="arrow")
    inner.tag_configure("bold", font=(theme.FONT_FAMILY, size, "bold"))
    inner.tag_configure("h1", font=(theme.FONT_FAMILY, size + 6, "bold"))
    inner.tag_configure("h2", font=(theme.FONT_FAMILY, size + 3, "bold"))
    inner.tag_configure(
        "code",
        font=(theme.FONT_FAMILY, max(size - 1, 9)),
        background=theme.resolve(theme.COLORS["code_bg"]),
        foreground=theme.resolve(theme.COLORS["code_fg"]),
    )
    _render(inner, text)
    inner.yview_moveto(0)
    box.configure(state="disabled")
    return box


def _render(widget: tk.Text, text: str) -> None:
    in_code = False
    for line in text.split("\n"):
        if line.strip().startswith("```"):
            in_code = not in_code
            continue
        if in_code:
            widget.insert("end", line + "\n", ("code",))
            continue
        if line.startswith("## "):
            _inline(widget, line[3:], ("h2",))
            widget.insert("end", "\n")
        elif line.startswith("# "):
            _inline(widget, line[2:], ("h1",))
            widget.insert("end", "\n")
        else:
            _inline(widget, line)
            widget.insert("end", "\n")
    if widget.get("1.0", "end-1c").endswith("\n"):
        widget.delete("end-2c", "end-1c")


def _inline(widget: tk.Text, line: str, base: tuple[str, ...] = ()) -> None:
    for part in _INLINE.split(line):
        if not part:
            continue
        if part.startswith("**") and part.endswith("**") and len(part) > 4:
            widget.insert("end", part[2:-2], base + ("bold",))
        elif part.startswith("`") and part.endswith("`") and len(part) > 2:
            widget.insert("end", part[1:-1], base + ("code",))
        else:
            widget.insert("end", part, base)


def confirm(
    app,
    message: str,
    on_confirm: Callable[[], None],
    *,
    confirm_label: str = "Ya, lanjutkan",
    danger: bool = True,
) -> None:
    dialog = ctk.CTkToplevel(app)
    dialog.title("Konfirmasi")
    dialog.geometry("440x210")
    dialog.resizable(False, False)
    dialog.transient(app)
    dialog.configure(fg_color=theme.COLORS["bg"])

    frame = ctk.CTkFrame(dialog, fg_color=theme.COLORS["panel"], corner_radius=16)
    frame.pack(fill="both", expand=True, padx=16, pady=16)

    ctk.CTkLabel(
        frame,
        text="Konfirmasi",
        font=font(11, "bold"),
        text_color=theme.COLORS["muted"],
        anchor="w",
    ).pack(fill="x", padx=12, pady=(4, 2))
    ctk.CTkLabel(
        frame,
        text=message,
        font=font(14),
        wraplength=380,
        justify="left",
        anchor="w",
    ).pack(fill="x", padx=12, pady=(0, 16))

    row = ctk.CTkFrame(frame, fg_color="transparent")
    row.pack(side="bottom", fill="x", padx=12, pady=(0, 8))

    def close() -> None:
        try:
            dialog.grab_release()
        except tk.TclError:
            pass
        dialog.destroy()

    def proceed() -> None:
        close()
        on_confirm()

    ctk.CTkButton(
        row,
        text="Kembali",
        width=100,
        height=34,
        corner_radius=9,
        fg_color="transparent",
        border_width=1,
        border_color=theme.COLORS["border"],
        text_color=theme.COLORS["text"],
        hover_color=theme.COLORS["chip"],
        command=close,
    ).pack(side="right", padx=(8, 0))
    ctk.CTkButton(
        row,
        text=confirm_label,
        width=150,
        height=34,
        corner_radius=9,
        fg_color=theme.COLORS["danger"] if danger else theme.COLORS["primary"],
        hover_color=theme.COLORS["danger_hover"] if danger else theme.COLORS["primary_hover"],
        command=proceed,
    ).pack(side="right")

    dialog.after(50, dialog.lift)
    dialog.grab_set()
