from nicegui import ui

COLORS = {
    "primary": "#5b5bd6",
    "secondary": "#16a394",
    "accent": "#f2a541",
}

HEAD_HTML = """
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap" rel="stylesheet">
<style>
:root { --qd-radius: 16px; --qd-gap: 1rem; }
body { font-family: 'Inter', ui-sans-serif, system-ui, sans-serif; }

.qd-shell { width: 100%; max-width: 1100px; margin: 0 auto; padding-left: 1rem; padding-right: 1rem; }
.qd-card { border-radius: var(--qd-radius); }
.qd-muted { opacity: .65; }
.qd-clamp-3 {
  display: -webkit-box;
  -webkit-line-clamp: 3;
  -webkit-box-orient: vertical;
  overflow: hidden;
}
.qd-clamp-3 p { margin: 0; }

.qd-grid-metrics {
  display: grid;
  gap: .75rem;
  grid-template-columns: repeat(2, minmax(0, 1fr));
}
.qd-grid-decks {
  display: grid;
  gap: var(--qd-gap);
  grid-template-columns: 1fr;
}
@media (min-width: 640px) {
  .qd-grid-metrics { grid-template-columns: repeat(4, minmax(0, 1fr)); }
}
@media (min-width: 800px) {
  .qd-grid-decks { grid-template-columns: repeat(2, minmax(0, 1fr)); }
}

.qd-hero { min-height: 14rem; }

.qd-reveal { animation: qd-pop .28s cubic-bezier(.2, .7, .2, 1); }
@keyframes qd-pop {
  from { opacity: 0; transform: translateY(8px); }
  to { opacity: 1; transform: translateY(0); }
}

.qd-deck-card { transition: box-shadow .2s ease, transform .2s ease; }
.qd-deck-card:hover { transform: translateY(-2px); }

@media (max-width: 640px) {
  .qd-hide-sm { display: none !important; }
}
</style>
<script>
document.addEventListener('keydown', function (event) {
  if (event.code === 'Space' && event.target === document.body &&
      document.body.classList.contains('qd-study')) {
    event.preventDefault();
  }
}, { passive: false });
</script>
"""


def apply_theme() -> None:
    ui.colors(
        primary=COLORS["primary"],
        secondary=COLORS["secondary"],
        accent=COLORS["accent"],
    )
    ui.page_title("Quickdraw")
    ui.add_head_html(HEAD_HTML)
