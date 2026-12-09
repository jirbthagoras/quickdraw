# Ringkasan Teknis Quickdraw

## Deskripsi Umum

Quickdraw adalah aplikasi kartu belajar (_flashcard_) berbasis Python yang menyimpan data secara lokal. Aplikasi ini menggunakan algoritma _spaced repetition_ (pengulangan berjarak) untuk membantu pengguna menghafal materi secara efektif dengan menampilkan kartu yang perlu diulang pada waktu yang optimal.

## Pustaka dan Teknologi yang Digunakan

### Pustaka Utama

1. **Typer** (≥0.12.0)
   - Framework untuk membangun antarmuka baris perintah (CLI) yang interaktif
   - Menyediakan menu navigasi, input pengguna, dan validasi parameter

2. **Rich** (≥13.9.0)
   - Library untuk membuat tampilan terminal yang indah dengan tabel, panel, dan format teks
   - Digunakan untuk menampilkan kartu, statistik, dan antarmuka CLI

3. **CustomTkinter** (≥5.2.0)
   - Toolkit GUI desktop modern yang dibangun di atas Tkinter (pustaka standar Python)
   - Menyediakan widget membulat, mode terang/gelap, dan dukungan high-DPI
   - Tidak memerlukan browser maupun server lokal

4. **TinyDB** (≥4.8.0)
   - Database NoSQL berbasis dokumen JSON yang ringan
   - Menyimpan semua dek dan kartu dalam file `data/database.json`
   - Tidak memerlukan server database terpisah

5. **Google GenAI** (≥1.0.0)
   - SDK untuk mengakses Gemini API
   - Digunakan untuk menghasilkan kartu belajar secara otomatis dari topik yang diberikan

6. **Python-dotenv** (≥1.0.1)
   - Mengelola konfigurasi lingkungan (environment variables)
   - Menyimpan kunci API Gemini di file `.env`

### Arsitektur Aplikasi

```
src/
├── models.py              # Model data (Card, Deck, CardStats)
├── repository.py          # Interface penyimpanan abstrak
├── storage.py             # Implementasi TinyDB
├── services/
│   ├── study_service.py   # Logika spaced repetition & statistik
│   ├── ai_service.py      # Integrasi Gemini API
│   ├── io_service.py      # Import/export Markdown
│   └── application_service.py  # Orchestration layer
├── desktop_main.py        # Entry point antarmuka desktop
├── ui/
│   ├── cli.py             # Entry point CLI
│   ├── menus.py           # Menu dan navigasi CLI
│   ├── display.py         # Rendering terminal dengan Rich
│   └── desktop/           # Antarmuka desktop (CustomTkinter)
│       ├── app.py         # Jendela utama & navigasi antar-tab
│       ├── state.py       # DesktopState & StudySession
│       ├── theme.py       # Warna (light/dark), font, appearance mode
│       ├── common.py      # Dialog konfirmasi, toast, render Markdown
│       └── views/
│           ├── decks.py          # Panel manajemen dek
│           ├── cards.py          # Panel manajemen kartu
│           ├── study.py          # Panel sesi belajar
│           ├── import_export.py  # Panel impor Markdown
│           └── ai.py             # Panel generasi AI
└── utils/
    └── helpers.py         # Fungsi utilitas (parsing tanggal, dll)
```

## Algoritma Spaced Repetition

Quickdraw menggunakan varian algoritma **SM-2** (_SuperMemo 2_), yang merupakan salah satu algoritma _spaced repetition_ paling populer.

### Variabel Kartu

Setiap kartu menyimpan statistik berikut (`CardStats`):

- **repetitions** (int): Jumlah kali kartu berhasil dijawab dengan benar berturut-turut
- **interval_days** (int): Jarak hari hingga kartu jatuh tempo lagi
- **ease_factor** (float): Faktor kemudahan, dimulai dari 2.5
- **next_review** (datetime): Waktu kartu jatuh tempo berikutnya
- **lapses** (int): Jumlah kali kartu dilupakan (dijawab salah)

### Skala Penilaian

Pengguna menilai seberapa mudah mengingat kartu dengan skala 1–4:

| Rating | Label   | Quality | Arti                                |
|--------|---------|---------|-------------------------------------|
| 1      | Ulangi  | 1       | Lupa total, perlu ulangi segera     |
| 2      | Sulit   | 3       | Ingat tapi sulit, perlu diperkuat   |
| 3      | Baik    | 4       | Ingat dengan lancar                 |
| 4      | Mudah   | 5       | Sangat mudah diingat                |

Rating dipetakan ke nilai `quality` internal (1, 3, 4, 5) untuk perhitungan algoritma.

### Rumus Algoritma

#### Jika Kartu Dilupakan (quality < 3, yaitu rating = 1)

```python
lapses += 1
repetitions = 0
interval_days = 0
ease_factor = max(1.3, ease_factor - 0.20)
next_review = now
```

**Penjelasan:**
- Kartu langsung jatuh tempo lagi (interval = 0)
- Streak pengulangan direset ke 0
- Faktor kemudahan berkurang 0.20 (minimum 1.3)
- Kartu ditandai sebagai "lupa" dan akan muncul lagi di sesi yang sama

#### Jika Kartu Diingat (quality ≥ 3, yaitu rating = 2, 3, atau 4)

**1. Hitung interval dasar:**

```python
if repetitions == 0:
    interval = 1 hari
elif repetitions == 1:
    interval = 6 hari
else:
    interval = round(interval_days_sebelumnya × ease_factor)
```

**2. Sesuaikan berdasarkan rating:**

```python
if rating == 2:  # Sulit
    interval = max(1, round(interval × 0.8))
elif rating == 4:  # Mudah
    interval = round(interval × 1.3)
```

**3. Update ease_factor:**

```python
ease_factor = max(
    1.3,
    ease_factor + (0.1 - (5 - quality) × (0.08 + (5 - quality) × 0.02))
)
```

**Penjelasan rumus ease_factor:**
- Rating 4 (quality=5): ease_factor naik +0.10
- Rating 3 (quality=4): ease_factor naik +0.00
- Rating 2 (quality=3): ease_factor turun -0.14
- Faktor kemudahan minimum adalah 1.3

**4. Update statistik:**

```python
repetitions += 1
interval_days = interval
next_review = now + timedelta(days=interval)
```

### Contoh Perhitungan

**Kartu baru (repetitions=0, ease_factor=2.5):**

| Percobaan | Rating | Quality | Interval | Repetitions | Ease Factor |
|-----------|--------|---------|----------|-------------|-------------|
| 1         | 3      | 4       | 1 hari   | 1           | 2.50        |
| 2         | 3      | 4       | 6 hari   | 2           | 2.50        |
| 3         | 4      | 5       | 20 hari  | 3           | 2.60        |
| 4         | 3      | 4       | 52 hari  | 4           | 2.60        |
| 5         | 2      | 3       | 108 hari | 5           | 2.46        |

**Jika dilupakan pada percobaan ke-3 (rating=1):**

| Percobaan | Rating | Quality | Interval | Repetitions | Ease Factor |
|-----------|--------|---------|----------|-------------|-------------|
| 1         | 3      | 4       | 1 hari   | 1           | 2.50        |
| 2         | 3      | 4       | 6 hari   | 2           | 2.50        |
| 3         | 1      | 1       | 0 hari   | 0 (reset)   | 2.30        |
| 4         | 3      | 4       | 1 hari   | 1           | 2.30        |

## Kategori dan Statistik Kartu

### Definisi Status Kartu

1. **Kartu Baru** (`new_cards`)
   - Belum pernah dipelajari sama sekali
   - Kriteria: `repetitions == 0 AND lapses == 0`

2. **Jatuh Tempo** (`due_today`)
   - Kartu yang sudah waktunya diulang
   - Kriteria: `next_review <= waktu_sekarang`

3. **Sedang Dipelajari** (`learning_cards`)
   - Kartu yang sudah dimulai tapi belum dikuasai
   - Kriteria: `repetitions > 0 AND interval_days < 21`

4. **Dikuasai** (`mastered_cards`)
   - Kartu yang intervalnya sudah 3 minggu atau lebih
   - Kriteria: `interval_days >= 21`

### Metrik Statistik Dek

Aplikasi menghitung dan menampilkan statistik berikut untuk setiap dek:

```python
@dataclass
class DeckStats:
    total_cards: int              # Total kartu dalam dek
    new_cards: int                # Kartu yang belum pernah dipelajari
    due_today: int                # Kartu yang jatuh tempo hari ini
    learning_cards: int           # Kartu dalam tahap belajar (interval < 21 hari)
    mastered_cards: int           # Kartu dikuasai (interval ≥ 21 hari)
    average_ease_factor: float    # Rata-rata faktor kemudahan
    total_lapses: int             # Total kali semua kartu dilupakan
```

**Persentase Penguasaan:**
```python
mastery = mastered_cards / total_cards
```

Ditampilkan sebagai progress bar di antarmuka desktop dan CLI.

## Kriteria Kartu Dikuasai

Sebuah kartu dianggap **dikuasai** (_mastered_) jika:

```
interval_days ≥ 21
```

**Penjelasan:**
- Interval 21 hari berarti kartu berhasil diingat dengan jarak minimal 3 minggu
- Ini menunjukkan materi sudah masuk ke memori jangka panjang
- Kartu masih bisa dilupakan; jika rating = 1, statusnya akan turun kembali

**Bagaimana mencapai status "Dikuasai":**

Jalur tercepat dengan rating sempurna:
1. Percobaan 1: rating 4 → interval 1 hari
2. Percobaan 2: rating 4 → interval 8 hari (6 × 1.3)
3. Percobaan 3: rating 4 → interval 27 hari (8 × 2.6 × 1.3) → **DIKUASAI**

Jalur normal dengan rating baik:
1. Percobaan 1: rating 3 → interval 1 hari
2. Percobaan 2: rating 3 → interval 6 hari
3. Percobaan 3: rating 3 → interval 15 hari (6 × 2.5)
4. Percobaan 4: rating 3 → interval 38 hari (15 × 2.5) → **DIKUASAI**

Kartu dengan banyak kesalahan akan membutuhkan lebih banyak percobaan karena:
- Setiap lupa (rating 1) mereset repetitions ke 0
- Ease factor berkurang, membuat interval tumbuh lebih lambat

## Mekanisme Sesi Belajar

### Kartu yang Ditampilkan

Saat memulai sesi belajar, aplikasi menampilkan semua kartu yang:
```python
next_review <= waktu_sekarang
```

Ini termasuk:
- Kartu baru (next_review = waktu pembuatan)
- Kartu yang sudah jatuh tempo
- Kartu yang baru saja dilupakan (interval = 0)

### Kebijakan Pengulangan dalam Sesi

**Penting:** Setiap kartu hanya muncul **satu kali per sesi**, bahkan jika dijawab "Ulangi" (rating 1).

**Alasan:**
- Mencegah sesi tanpa akhir (infinite loop)
- Kartu yang dilupakan langsung dijadwalkan untuk hari yang sama (interval=0)
- Kartu tersebut akan muncul di sesi belajar berikutnya

**Contoh:**
```
Sesi 1 (pukul 10:00):
  - Kartu A (jatuh tempo): rating 1 → interval 0, next_review = 10:00
  - Kartu B: rating 3 → interval 1 hari
  - Kartu C: rating 4 → interval 6 hari

Sesi 2 (pukul 10:05, hari yang sama):
  - Kartu A muncul lagi (sudah jatuh tempo sejak 10:00)
  - Bisa diulang hingga berhasil

Sesi 3 (hari berikutnya):
  - Kartu A (jika masih interval 0)
  - Kartu B (interval 1 hari sudah habis)
```

## Fitur Generasi Kartu dengan AI

Aplikasi dapat membuat kartu secara otomatis menggunakan **Google Gemini API**.

### Model yang Digunakan

```python
model_name = "gemini-2.0-flash-exp"
```

### Proses Generasi

1. **Input pengguna:**
   - Topik (contoh: "Fotosintesis")
   - Nama dek tujuan
   - Jumlah kartu (5–30)
   - Kunci API dibaca otomatis dari `GEMINI_API_KEY` di `.env` (tidak diisi di UI)

2. **Prompt ke model:**
   ```
   Buat {jumlah} kartu belajar tentang {topik} dalam bahasa Indonesia.
   Format: JSON dengan array "cards", setiap kartu punya "front" dan "back".
   Sisi depan: pertanyaan atau petunjuk.
   Sisi belakang: jawaban lengkap dengan penjelasan.
   ```

3. **Validasi:**
   - Response harus berupa JSON valid
   - Setiap kartu harus memiliki field `front` dan `back` yang tidak kosong
   - Timeout: 60 detik

4. **Pratinjau:**
   - Semua kartu ditampilkan untuk ditinjau sebelum disimpan
   - Pengguna bisa membuang atau menyimpan ke dek

5. **Duplikasi:**
   - Kartu dengan `front` yang sama persis dengan kartu existing di dek akan dilewati
   - Hanya kartu baru yang ditambahkan

### Error Handling

- **Timeout:** Jika Gemini tidak merespons dalam 60 detik → error `AIServiceError`
- **API Error:** HTTP 504 atau `DEADLINE_EXCEEDED` → diterjemahkan ke pesan Indonesia
- **JSON Invalid:** Respons tidak bisa di-parse → error dengan pesan jelas

## Format Impor Markdown

Aplikasi mendukung impor kartu dari file `.md`:

### Sintaks

```markdown
Sisi depan kartu pertama
---
Sisi belakang kartu pertama
***
Sisi depan kartu kedua
---
Sisi belakang kartu kedua
```

**Pemisah:**
- `---` memisahkan sisi depan dan belakang
- `***` memisahkan antar kartu

**Blok kode:**
Pemisah `---` dan `***` di dalam blok kode berpagar (` ``` `) diabaikan:

````markdown
Bagaimana menulis garis horizontal dalam Markdown?
---
Gunakan `---` pada satu baris tersendiri.

```markdown
---
```
````

### Proses Impor

1. **Upload file** `.md` (maksimal 2 MB, encoding UTF-8)
2. **Parsing** dengan fungsi `parse_markdown_cards()`
3. **Pratinjau:**
   - Jumlah total kartu di file
   - Kartu baru (yang belum ada)
   - Duplikat (sisi depan sama persis)
   - Pratinjau 5 kartu pertama
4. **Konfirmasi** → kartu baru ditambahkan ke dek

**Deteksi duplikat:**
```python
existing_fronts = {card.front for card in deck.cards}
if new_card.front in existing_fronts:
    skip  # Duplikat dilewati
```

## Penyimpanan Data Lokal

### Struktur File

```
Quickdraw/
├── data/
│   └── database.json    # Database TinyDB
├── .env                 # Kunci API (tidak di-commit)
└── samples/
    └── sample_deck.md   # Contoh file impor
```

### Format Database (TinyDB)

```json
{
  "decks": {
    "1": {
      "id": "a3f9c2e1",
      "name": "Biologi Kelas 11",
      "created_at": "2026-12-05T10:30:00.000Z",
      "cards": [
        {
          "id": "b7d4e8a2",
          "front": "Apa itu sel?",
          "back": "Unit terkecil kehidupan.",
          "stats": {
            "repetitions": 3,
            "interval_days": 15,
            "ease_factor": 2.5,
            "next_review": "2026-12-20T10:30:00.000Z",
            "lapses": 0
          }
        }
      ]
    }
  }
}
```

**Keuntungan TinyDB:**
- Tidak perlu instalasi database server
- File JSON human-readable
- Query dengan Python API yang sederhana
- Cocok untuk penyimpanan lokal single-user

## Antarmuka Pengguna

### CLI (Command-Line Interface)

**Pustaka:** Typer + Rich

**Fitur:**
- Menu interaktif dengan navigasi 0-9
- Tabel kartu dengan pagination (20 kartu/halaman)
- Panel berwarna untuk sesi belajar
- Konfirmasi Y/N untuk operasi destruktif
- Input multiline untuk kartu panjang (`:selesai`)
- Token navigasi (`:kembali`, `0`) untuk kembali ke menu sebelumnya
- Filter pencarian dan filter kartu jatuh tempo

**Perintah:**
```bash
python -m src.main
```

### Desktop UI (CustomTkinter)

**Pustaka:** CustomTkinter di atas Tkinter 8.6 (tanpa browser/server)

**Arsitektur:**
- **Proses tunggal:** aplikasi desktop berjalan dalam satu proses; tidak ada server lokal
- **State lokal:** `DesktopState` dan `StudySession` menyimpan state antarmuka
- **Update langsung:** setiap panel (`View`) memiliki `refresh()` yang membangun ulang bagian dinamisnya
- **Generasi AI:** dijalankan pada `threading.Thread` agar jendela tidak membeku; hasil dikirim balik ke thread utama melalui `after()`

**Fitur:**
- 5 tab: Dek, Kartu, Belajar, Impor, Buat AI
- Mode tampilan terang/gelap/sistem (tombol "Tema" di sidebar)
- Grid dek responsif (2 kolom pada jendela lebar, 1 kolom pada jendela sempit)
- `CTkScrollableFrame` untuk daftar dek, kartu, dan pratinjau
- Keyboard shortcuts di tab Belajar:
  - `Space`: Lihat jawaban
  - `1`, `2`, `3`, `4`: Beri rating
  - `Esc`: Akhiri sesi
- Progress bar, session summary, dan dialog konfirmasi
- Impor Markdown melalui dialog berkas (`filedialog`)
- Pratinjau kartu AI dengan tombol simpan/buang

**Keyboard pada Tkinter:**
```python
# Hanya aktif saat tab Belajar terbuka dan sesi berjalan
app.bind("<space>", handler)     # buka jawaban
app.bind("<Key-1>", handler)     # rating 1..4
app.bind("<Key-4>", handler)
app.bind("<Escape>", handler)    # akhiri sesi
# handler mengembalikan "break" agar event tidak diproses lebih lanjut
```

**Menjalankan:**
```bash
python -m src.desktop_main
```

## Kesimpulan

Quickdraw mengimplementasikan sistem _spaced repetition_ yang terbukti efektif berdasarkan algoritma SM-2 dengan modifikasi:

1. **Skala 4-tingkat** (bukan 6) untuk kemudahan penggunaan
2. **Kebijakan satu-kartu-per-sesi** untuk mencegah infinite loop
3. **Threshold 21 hari** untuk status "Dikuasai"
4. **Ease factor dinamis** yang menyesuaikan kesulitan kartu berdasarkan performa

Kombinasi CLI dan Desktop UI (CustomTkinter) memberikan fleksibilitas: CLI untuk workflow cepat di terminal, Desktop UI untuk pengalaman visual yang lebih kaya dengan statistik real-time dan mode gelap.

Semua data tersimpan lokal dalam format JSON, memberikan kontrol penuh dan privasi kepada pengguna tanpa memerlukan koneksi internet (kecuali untuk fitur AI).
