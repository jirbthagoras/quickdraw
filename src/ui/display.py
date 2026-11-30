from datetime import datetime, timezone
from collections.abc import Callable

from rich.console import Console
from rich.markdown import Markdown
from rich.panel import Panel
from rich.table import Table
from rich.text import Text

from src.models import Card, Deck
from src.services.study_service import DeckStats
from src.utils.helpers import parse_utc

console = Console()


def show_decks(
    decks: list[Deck], stats_for: Callable[[Deck], DeckStats]
) -> None:
    table = Table(title="Dek Anda")
    table.add_columns("Nama", "Kartu", "Jatuh Tempo", "Dikuasai")
    for deck in decks:
        stats: DeckStats = stats_for(deck)
        table.add_row(
            Text(deck.name),
            str(stats.total_cards),
            str(stats.due_today),
            str(stats.mastered_cards),
        )
    console.print(table)


def show_main_menu() -> None:
    choices = Table.grid(padding=(0, 2))
    choices.add_column(style="bold cyan", justify="right")
    choices.add_column()
    choices.add_row("1", "Mulai sesi belajar")
    choices.add_row("2", "Kelola dek")
    choices.add_row("3", "Kelola kartu")
    choices.add_row("4", "Impor dek Markdown")
    choices.add_row("5", "Buat dek dengan kecerdasan buatan")
    choices.add_row("0", "Keluar")
    console.print(
        Panel.fit(
            choices,
            title="[bold cyan]QUICKDRAW[/bold cyan]",
            subtitle="[dim]Belajar - Ulangi - Kuasai[/dim]",
            border_style="cyan",
            padding=(1, 2),
        )
    )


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


def show_card_table(cards: list[Card], title: str = "Kartu") -> None:
    table = Table(title=title)
    table.add_columns("ID", "Depan", "Belakang", "Status", "Interval (hari)")
    for card in cards:
        if card.stats.repetitions == 0 and card.stats.lapses == 0:
            status = "Baru"
        elif parse_utc(card.stats.next_review) <= datetime.now(timezone.utc):
            status = "Jatuh tempo"
        elif card.stats.interval_days >= 21:
            status = "Dikuasai"
        else:
            status = "Sedang dipelajari"
        table.add_row(
            card.id,
            _short_text(card.front),
            _short_text(card.back),
            status,
            str(card.stats.interval_days),
        )
    console.print(table)


def _short_text(value: str, max_length: int = 38) -> Text:
    line = " ".join(value.splitlines())
    if len(line) > max_length:
        line = line[: max_length - 1] + "…"
    return Text(line)


def show_card_details(card: Card) -> None:
    console.print(Panel(Markdown(card.front), title="Sisi depan"))
    console.print(Panel(Markdown(card.back), title="Sisi belakang"))
    console.print(
        f"Pengulangan: {card.stats.repetitions} | "
        f"Interval: {card.stats.interval_days} hari | "
        f"Faktor kemudahan: {card.stats.ease_factor:.2f} | "
        f"Jumlah lupa: {card.stats.lapses}"
    )


def show_study_card(card: Card, index: int, total: int) -> None:
    console.print(
        Panel.fit(
            Markdown(card.front),
            title=f"[bold]Pertanyaan {index} dari {total}[/bold]",
            border_style="cyan",
            padding=(1, 2),
            width=min(console.width, 72),
        )
    )
    console.input("[dim]Tekan Enter untuk melihat jawaban...[/dim]")
    console.print(
        Panel.fit(
            Markdown(card.back),
            title="[bold green]Jawaban[/bold green]",
            border_style="green",
            padding=(1, 2),
            width=min(console.width, 72),
        )
    )


def preview_cards(cards: list[Card], title: str) -> None:
    console.print(Panel.fit(title, style="bold cyan", padding=(0, 2)))
    for index, card in enumerate(cards, start=1):
        console.print(
            Panel.fit(
                Markdown(card.front),
                title=f"[bold cyan]{index}. Sisi depan[/bold cyan]",
                border_style="cyan",
                padding=(1, 2),
                width=min(console.width, 72),
            )
        )
        console.print(
            Panel.fit(
                Markdown(card.back),
                title=f"[bold green]{index}. Sisi belakang[/bold green]",
                border_style="green",
                padding=(1, 2),
                width=min(console.width, 72),
            )
        )
