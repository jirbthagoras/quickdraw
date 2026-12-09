import customtkinter as ctk

from src.services.application_service import QuickdrawActions
from src.ui.desktop import theme
from src.ui.desktop.common import clear_children, font
from src.ui.desktop.context import DesktopContext
from src.ui.desktop.views import ai, cards, decks, import_export, study

_NAV = (
    ("decks", "Dek"),
    ("cards", "Kartu"),
    ("study", "Belajar"),
    ("import", "Impor"),
    ("ai", "Buat AI"),
)

_TOAST_COLORS = {
    "info": (theme.COLORS["panel_alt"], theme.COLORS["text"]),
    "success": (theme.COLORS["success"], ("#ffffff", "#ffffff")),
    "error": (theme.COLORS["danger"], ("#ffffff", "#ffffff")),
    "warning": (theme.COLORS["warning"], ("#ffffff", "#ffffff")),
}


class QuickdrawApp(ctk.CTk):
    def __init__(self, actions: QuickdrawActions) -> None:
        super().__init__()
        theme.apply_theme(self, mode="system")
        self.title("Quickdraw")
        self.geometry("1240x800")
        self.minsize(900, 640)
        self.configure(fg_color=theme.COLORS["bg"])

        self.actions = actions
        self.ctx = DesktopContext(self, actions)
        self.current_key: str | None = None
        self._mode_index = 0
        self._toast = None
        self._nav_buttons: dict[str, ctk.CTkButton] = {}

        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)

        self._build_sidebar()
        self._build_content()
        self.show_view("decks")

    def _build_sidebar(self) -> None:
        sidebar = ctk.CTkFrame(
            self,
            width=224,
            corner_radius=0,
            fg_color=theme.COLORS["panel"],
            border_width=0,
        )
        sidebar.grid(row=0, column=0, sticky="nsew")
        sidebar.grid_propagate(False)
        sidebar.grid_rowconfigure(6, weight=1)

        brand = ctk.CTkFrame(sidebar, fg_color="transparent")
        brand.grid(row=0, column=0, sticky="w", padx=18, pady=(22, 18))
        logo = ctk.CTkFrame(
            brand, width=36, height=36, corner_radius=10, fg_color=theme.COLORS["primary"]
        )
        logo.pack(side="left")
        logo.pack_propagate(False)
        ctk.CTkLabel(
            logo,
            text="Q",
            font=font(20, "bold"),
            text_color=("#ffffff", "#ffffff"),
        ).place(relx=0.5, rely=0.5, anchor="center")
        names = ctk.CTkFrame(brand, fg_color="transparent")
        names.pack(side="left", padx=(10, 0))
        ctk.CTkLabel(
            names,
            text="Quickdraw",
            font=font(19, "bold"),
            text_color=theme.COLORS["text"],
        ).pack(anchor="w")
        ctk.CTkLabel(
            names,
            text="Kartu belajar lokal",
            font=font(11),
            text_color=theme.COLORS["muted"],
        ).pack(anchor="w")

        for offset, (key, label) in enumerate(_NAV):
            button = ctk.CTkButton(
                sidebar,
                text=label,
                anchor="w",
                height=40,
                corner_radius=10,
                font=font(14, "bold"),
                fg_color="transparent",
                hover_color=theme.COLORS["panel_alt"],
                text_color=theme.COLORS["muted"],
                command=lambda name=key: self.show_view(name),
            )
            button.grid(row=1 + offset, column=0, sticky="ew", padx=14, pady=3)
            self._nav_buttons[key] = button

        self._appearance_button = ctk.CTkButton(
            sidebar,
            text=self._appearance_text(),
            height=38,
            corner_radius=10,
            font=font(13),
            fg_color=theme.COLORS["panel_alt"],
            hover_color=theme.COLORS["border"],
            text_color=theme.COLORS["text"],
            command=self._cycle_appearance,
        )
        self._appearance_button.grid(
            row=7, column=0, sticky="ew", padx=14, pady=(10, 22)
        )

    def _build_content(self) -> None:
        content = ctk.CTkFrame(self, fg_color="transparent", corner_radius=0)
        content.grid(row=0, column=1, sticky="nsew", padx=0, pady=0)
        content.grid_rowconfigure(0, weight=1)
        content.grid_columnconfigure(0, weight=1)

        self._frames = {
            "decks": decks.DecksView(content, self.ctx),
            "cards": cards.CardsView(content, self.ctx),
            "study": study.StudyView(content, self.ctx),
            "import": import_export.ImportView(content, self.ctx),
            "ai": ai.AIView(content, self.ctx),
        }
        for key, frame in self._frames.items():
            self.ctx.register(key, frame)
            frame.grid(row=0, column=0, sticky="nsew")

    def show_view(self, key: str) -> None:
        if key not in self._frames:
            return
        self.current_key = key
        for name, frame in self._frames.items():
            if name == key:
                frame.grid()
            else:
                frame.grid_remove()
        for name, button in self._nav_buttons.items():
            active = name == key
            button.configure(
                fg_color=theme.COLORS["primary"] if active else "transparent",
                text_color=("#ffffff", "#ffffff")
                if active
                else theme.COLORS["muted"],
                hover_color=theme.COLORS["primary_hover"]
                if active
                else theme.COLORS["panel_alt"],
            )
        view = self.ctx.views.get(key)
        if view is not None and hasattr(view, "on_show"):
            view.on_show()

    def _appearance_text(self) -> str:
        mode = theme.APPEARANCE_CYCLE[self._mode_index]
        return f"Tema: {theme.APPEARANCE_LABELS[mode]}"

    def _cycle_appearance(self) -> None:
        self._mode_index = (self._mode_index + 1) % len(theme.APPEARANCE_CYCLE)
        mode = theme.APPEARANCE_CYCLE[self._mode_index]
        ctk.set_appearance_mode(mode)
        self._appearance_button.configure(text=self._appearance_text())
        for view in self.ctx.views.values():
            view.refresh()

    def toast(self, message: str, kind: str = "info") -> None:
        if self._toast is not None:
            try:
                self._toast.destroy()
            except Exception:
                pass
            self._toast = None
        fg, text = _TOAST_COLORS.get(kind, _TOAST_COLORS["info"])
        toast = ctk.CTkLabel(
            self,
            text=message,
            fg_color=fg,
            text_color=text,
            corner_radius=12,
            font=font(13, "bold"),
            wraplength=420,
            justify="left",
            padx=18,
            pady=12,
        )
        toast.place(relx=1.0, rely=0.0, x=-24, y=24, anchor="ne")
        toast.lift()
        self._toast = toast
        self.after(3600, self._dismiss_toast)

    def _dismiss_toast(self) -> None:
        if self._toast is not None:
            try:
                self._toast.destroy()
            except Exception:
                pass
            self._toast = None


def run(actions: QuickdrawActions) -> None:
    app = QuickdrawApp(actions)
    app.mainloop()
