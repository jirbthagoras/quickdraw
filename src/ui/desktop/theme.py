import tkinter.font as tkfont

import customtkinter as ctk

COLORS: dict[str, str | tuple[str, str]] = {
    "bg": ("#f3f4f9", "#14161d"),
    "panel": ("#ffffff", "#1b1e27"),
    "panel_alt": ("#eef0f7", "#232733"),
    "text": ("#1c2130", "#e8ebf3"),
    "muted": ("#6b7280", "#9aa4b2"),
    "border": ("#e0e3ee", "#2a2e3a"),
    "primary": ("#5b5bd6", "#7b7bf0"),
    "primary_hover": ("#4a4ac0", "#6666dd"),
    "danger": ("#e5484d", "#ef5a5f"),
    "danger_hover": ("#c93b40", "#d84c51"),
    "success": ("#2f9e44", "#4cc164"),
    "warning": ("#e08c1a", "#f2a541"),
    "code_bg": ("#eceef5", "#2c3040"),
    "code_fg": ("#3b3f52", "#c7cdea"),
    "chip": ("#eef0f7", "#232733"),
}

STATUS_TINTS: dict[str, tuple[tuple[str, str], str]] = {
    "new": (("#ecebff", "#2a2b45"), "#6b6bf0"),
    "due": (("#fdeaea", "#3a2326"), "#e5484d"),
    "learning": (("#fff1dd", "#3a2f1e"), "#d98a1c"),
    "mastered": (("#e7f6ec", "#20342a"), "#2f9e44"),
}
STATUS_LABELS = {
    "new": "Baru",
    "due": "Jatuh tempo",
    "learning": "Sedang dipelajari",
    "mastered": "Dikuasai",
}

FONT_CANDIDATES = (
    "Inter",
    "Segoe UI",
    "SF Pro Display",
    "Helvetica Neue",
    "DejaVu Sans",
    "Arial",
)
FONT_FAMILY = "DejaVu Sans"
APPEARANCE_CYCLE = ("system", "light", "dark")
APPEARANCE_LABELS = {"system": "Sistem", "light": "Terang", "dark": "Gelap"}


def apply_theme(root, mode: str = "system") -> None:
    global FONT_FAMILY
    ctk.set_appearance_mode(mode)
    ctk.set_default_color_theme("dark-blue")
    families = set(tkfont.families(root))
    for candidate in FONT_CANDIDATES:
        if candidate in families:
            FONT_FAMILY = candidate
            break


def font(size: int, weight: str = "normal") -> ctk.CTkFont:
    return ctk.CTkFont(family=FONT_FAMILY, size=size, weight=weight)


def resolve(color: str | tuple[str, str]) -> str:
    if isinstance(color, tuple):
        return color[1] if ctk.get_appearance_mode() == "Dark" else color[0]
    return color
