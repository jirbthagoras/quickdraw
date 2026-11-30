# Quickdraw

Quickdraw adalah aplikasi kartu belajar berbasis terminal yang menyimpan data
secara lokal. Aplikasi ini dibuat dengan Python, Typer, Rich, dan TinyDB.

## Menjalankan aplikasi

Gunakan Python 3.11 atau yang lebih baru:

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python -m src.main
```

Aplikasi akan membuat `data/database.json` saat pertama kali dijalankan. Untuk
membuat dek dengan AI, salin `.env.example` menjadi `.env`, lalu masukkan kunci
API Gemini. Anda juga dapat memasukkan kunci saat diminta. Semua kartu yang
dihasilkan AI ditampilkan terlebih dahulu dan baru disimpan setelah Anda
menyetujui. Gemini diminta membuat pertanyaan dan jawaban dalam bahasa Indonesia.
Permintaan Gemini akan dihentikan setelah 60 detik dan menampilkan pesan galat
agar Anda dapat mencoba kembali.

## Format impor

Pisahkan kartu dengan baris berisi `***`. Pisahkan sisi depan dan sisi belakang
kartu dengan baris berisi `---`. Pemisah tersebut diabaikan jika berada di dalam
blok kode berpagar.

```markdown
Apa hasil dari `len()`?
---
Jumlah elemen dalam suatu urutan atau koleksi.
***
Bagaimana menulis garis horizontal dalam Markdown?
---
Gunakan `---` pada satu baris tersendiri.
```

Menu impor akan menampilkan pratinjau kartu sebelum meminta konfirmasi. Jika
diimpor ke dek yang sudah ada, kartu baru akan ditambahkan dan kartu dengan teks
sisi depan yang sama persis akan dilewati.

## Jadwal belajar

Kartu yang dinilai Ulangi akan langsung jatuh tempo. Namun, setiap sesi belajar
hanya menampilkan satu kali setiap kartu yang sudah jatuh tempo saat sesi
dimulai. Dengan begitu, sesi tetap memiliki akhir dan kartu tersebut dapat
dipelajari kembali di sesi berikutnya.
