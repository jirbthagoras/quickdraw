from datetime import datetime, timezone
from collections.abc import Callable

from rich.console import Console
from rich.markdown import Markdown
from rich.panel import Panel
from rich.rule import Rule
from rich.table import Table
from rich.text import Text

from src.models import Card, Deck
from src.services.study_service import DeckStats
from src.utils.helpers import parse_utc

console = Console()

_NOTICE_STYLES = {
    "success": "green",
    "error": "red",
    "warning": "yellow",
    "info": "cyan",
}
_NOTICE_SYMBOLS = {
    "success": "✔",
    "error": "✖",
    "warning": "!",
    "info": "•",
}


def clear_screen() -> None:
    if console.is_terminal:
        console.clear()


def notice_text(message: str, kind: str = "info") -> Text:
    style = _NOTICE_STYLES.get(kind, "cyan")
    symbol = _NOTICE_SYMBOLS.get(kind, "•")
    return Text(f"{symbol} {message}", style=style)


def print_notice(message: str, kind: str = "info") -> None:
    console.print(notice_text(message, kind))


def screen_header(context: str, status: str = "") -> None:
    width = console.width
    if len(context) + len(status) + 16 > width:
        console.print(Text("QUICKDRAW", style="bold cyan"))
        if context:
            console.print(
                Text(_truncate(context, max(10, width - 2)), style="bold")
            )
        if status:
            console.print(
                Text(_truncate(status, max(10, width - 2)), style="dim")
            )
        console.print(Rule(style="cyan"))
        return
    left = Text("QUICKDRAW", style="bold cyan")
    if context:
        left.append(" › ", style="dim")
        left.append(context, style="bold")
    if status:
        header = Table.grid(expand=True)
        header.add_column(justify="left")
        header.add_column(justify="right", no_wrap=True)
        header.add_row(left, Text(status, style="dim"))
        console.print(header)
    else:
        console.print(left)
    console.print(Rule(style="cyan"))


def screen_footer(hints: str) -> None:
    if not hints:
        return
    console.print(Rule(style="dim"))
    console.print(Text(hints, style="dim"))


def begin_screen(
    context: str,
    status: str = "",
    notice: Text | str | None = None,
) -> None:
    clear_screen()
    screen_header(context, status)
    if notice is not None:
        console.print(
            notice if isinstance(notice, Text) else notice_text(str(notice))
        )


def end_screen(hints: str = "") -> None:
    screen_footer(hints)


def pause(prompt: str = "Enter untuk kembali") -> None:
    if not console.is_terminal:
        return
    try:
        console.input(Text(f"{prompt} › ", style="dim"))
    except EOFError:
        pass


def _truncate(value: str, max_length: int) -> str:
    line = " ".join(value.replace("```", " ").split())
    if len(line) > max_length:
        line = line[: max_length - 1] + "…"
    return line


def _option_panel(options: list[tuple[str, str]]) -> None:
    if not options:
        return
    choices = Table.grid(padding=(0, 2))
    choices.add_column(style="bold cyan", justify="right", no_wrap=True)
    choices.add_column()
    for number, label in options:
        choices.add_row(number, label)
    console.print(
        Panel.fit(
            choices,
            border_style="cyan",
            padding=(1, 2),
        )
    )


def show_decks(
    decks: list[Deck], stats_for: Callable[[Deck], DeckStats]
) -> None:
    width = console.width
    show_total = width >= 55
    show_mastered = width >= 80
    due_header = "Jatuh Tempo" if width >= 55 else "Jatuh"
    fixed = 5 + len(due_header) + 10
    if show_total:
        fixed += 8
    if show_mastered:
        fixed += 10
    name_width = max(10, width - fixed)

    table = Table(title="Dek Anda", expand=False)
    table.add_column("No.", justify="right", style="bold cyan", no_wrap=True)
    table.add_column("Nama", overflow="ellipsis", max_width=name_width)
    if show_total:
        table.add_column("Kartu", justify="right", no_wrap=True)
    table.add_column(due_header, justify="right", no_wrap=True)
    if show_mastered:
        table.add_column("Dikuasai", justify="right", no_wrap=True)
    for number, deck in enumerate(decks, start=1):
        stats: DeckStats = stats_for(deck)
        row = [str(number), _truncate(deck.name, name_width)]
        if show_total:
            row.append(str(stats.total_cards))
        row.append(str(stats.due_today))
        if show_mastered:
            row.append(str(stats.mastered_cards))
        table.add_row(*row)
    console.print(table)


def show_main_menu(status: str = "", notice: Text | str | None = None) -> None:
    begin_screen("Menu Utama", status, notice)
    _option_panel(
        [
            ("1", "Mulai sesi belajar"),
            ("2", "Kelola dek"),
            ("3", "Kelola kartu"),
            ("4", "Impor dek Markdown"),
            ("5", "Buat dek dengan AI"),
            ("0", "Keluar"),
        ]
    )
    end_screen("0/q Keluar · ? Bantuan")


def show_menu(
    title: str,
    options: list[tuple[str, str]],
    *,
    subtitle: str = "",
    status: str = "",
    notice: Text | str | None = None,
    hints: str = "0 Kembali",
    context: str | None = None,
    clear: bool = True,
) -> None:
    if clear:
        clear_screen()
    screen_header(context or title, status)
    if notice is not None:
        console.print(
            notice if isinstance(notice, Text) else notice_text(str(notice))
        )
    if subtitle:
        console.print(Text(subtitle, style="dim"))
    _option_panel(options)
    end_screen(hints)


def show_stats(deck: Deck, stats: DeckStats) -> None:
    table = Table(title=f"Statistik — {deck.name}")
    table.add_column("Metrik")
    table.add_column("Nilai", justify="right")
    values = (
        ("Jumlah kartu", stats.total_cards),
        ("Kartu baru", stats.new_cards),
        ("Jatuh tempo", stats.due_today),
        ("Sedang dipelajari", stats.learning_cards),
        ("Dikuasai", stats.mastered_cards),
        ("Rata-rata faktor kemudahan", f"{stats.average_ease_factor:.2f}"),
        ("Jumlah lupa", stats.total_lapses),
    )
    for label, value in values:
        table.add_row(label, str(value))
    console.print(table)


def _status_label(card: Card, *, short: bool = False) -> str:
    if card.stats.repetitions == 0 and card.stats.lapses == 0:
        return "Baru"
    if parse_utc(card.stats.next_review) <= datetime.now(timezone.utc):
        return "Jatuh tempo"
    if card.stats.interval_days >= 21:
        return "Kuasai" if short else "Dikuasai"
    return "Belajar" if short else "Sedang dipelajari"


def show_card_table(
    cards: list[Card], title: str = "Kartu", first_number: int = 1
) -> None:
    width = console.width
    show_back = width >= 80
    show_interval = width >= 100
    short_status = width < 60
    if show_back:
        text_width = max(12, (width - 45) // 2)
    else:
        text_width = max(12, width - 32)

    table = Table(title=_truncate(title, max(20, width - 4)), expand=False)
    table.add_column("No.", justify="right", style="bold cyan", no_wrap=True)
    table.add_column("Depan", overflow="ellipsis", max_width=text_width)
    if show_back:
        table.add_column(
            "Belakang", overflow="ellipsis", max_width=text_width
        )
    table.add_column("Status", no_wrap=True)
    if show_interval:
        table.add_column("Interval", justify="right", no_wrap=True)

    for number, card in enumerate(cards, start=first_number):
        row = [
            str(number),
            _truncate(card.front, text_width),
        ]
        if show_back:
            row.append(_truncate(card.back, text_width))
        row.append(_status_label(card, short=short_status))
        if show_interval:
            row.append(str(card.stats.interval_days))
        table.add_row(*row)
    console.print(table)


def show_card_details(card: Card) -> None:
    panel_width = min(console.width, 90)
    console.print(
        Panel(
            Markdown(card.front),
            title="Sisi depan",
            border_style="cyan",
            padding=(1, 2),
            width=panel_width,
        )
    )
    console.print(
        Panel(
            Markdown(card.back),
            title="Sisi belakang",
            border_style="green",
            padding=(1, 2),
            width=panel_width,
        )
    )
    stats = Table.grid(padding=(0, 2))
    stats.add_column(style="dim")
    stats.add_column()
    stats.add_row("Pengulangan", str(card.stats.repetitions))
    stats.add_row("Interval", f"{card.stats.interval_days} hari")
    stats.add_row("Faktor kemudahan", f"{card.stats.ease_factor:.2f}")
    stats.add_row("Jumlah lupa", str(card.stats.lapses))
    console.print(stats)
    pause()


def show_study_card(card: Card, index: int, total: int) -> bool:
    panel_width = min(console.width, 72)
    console.print(
        Panel.fit(
            Markdown(card.front),
            title=f"[bold]Pertanyaan {index}/{total}[/bold]",
            border_style="cyan",
            padding=(1, 2),
            width=panel_width,
        )
    )
    try:
        action = console.input(
            Text("Enter: jawaban · 0: selesai › ", style="dim")
        )
    except EOFError:
        return False
    if action.strip().casefold() in {"0", "q"}:
        return False
    console.print(
        Panel.fit(
            Markdown(card.back),
            title="[bold green]Jawaban[/bold green]",
            border_style="green",
            padding=(1, 2),
            width=panel_width,
        )
    )
    return True


def preview_cards(cards: list[Card], title: str) -> None:
    if not cards:
        console.print(Text("Tidak ada kartu untuk ditampilkan.", style="dim"))
        return
    width = console.width
    text_width = max(12, (width - 30) // 2)
    table = Table(title=_truncate(title, max(20, width - 4)), expand=False)
    table.add_column("No.", justify="right", style="bold cyan", no_wrap=True)
    table.add_column("Depan", overflow="ellipsis", max_width=text_width)
    table.add_column("Belakang", overflow="ellipsis", max_width=text_width)
    for index, card in enumerate(cards, start=1):
        table.add_row(
            str(index),
            _truncate(card.front, text_width),
            _truncate(card.back, text_width),
        )
    console.print(table)


def show_study_summary(
    deck_name: str, counts: dict[int, int], remaining_due: int
) -> None:
    total = sum(counts.values())
    table = Table.grid(padding=(0, 3))
    table.add_column(style="dim")
    table.add_column(justify="right", style="bold")
    table.add_row("Dinilai", str(total))
    for rating, label in ((1, "Ulangi"), (2, "Sulit"), (3, "Baik"), (4, "Mudah")):
        table.add_row(label, str(counts.get(rating, 0)))
    table.add_row("Jatuh tempo tersisa", str(remaining_due))
    console.print(
        Panel.fit(
            table,
            title=Text(f"Sesi selesai — {deck_name}", style="bold green"),
            border_style="green",
            padding=(1, 2),
        )
    )
