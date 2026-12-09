# Quickdraw

Quickdraw adalah aplikasi kartu belajar yang menyimpan data secara lokal.
Aplikasi ini dibuat dengan Python, Typer, Rich, CustomTkinter, dan TinyDB. Anda
dapat menggunakan antarmuka terminal atau antarmuka desktop (GUI).

## Menjalankan aplikasi

Gunakan Python 3.11 atau yang lebih baru:

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python -m src.main
```

Untuk menggunakan antarmuka desktop, jalankan perintah berikut dari folder
proyek:

```bash
python -m src.desktop_main
```

Jendela aplikasi Quickdraw akan terbuka. Antarmuka desktop memerlukan Tkinter
(biasanya sudah tersedia bersama Python). CLI tetap tersedia melalui
`python -m src.main`.

Aplikasi akan membuat `data/database.json` saat pertama kali dijalankan. Untuk
membuat dek dengan AI, salin `.env.example` menjadi `.env`, lalu masukkan kunci
API Gemini. Kunci dibaca otomatis dari `.env`, jadi antarmuka tidak meminta kunci
lagi. Semua kartu yang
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
sisi depan yang sama persis akan dilewati. Pratinjau dibatasi hingga lima kartu
baru dan jumlah duplikat yang dilewati ditampilkan sebelum konfirmasi.

## Navigasi dan masukan

Tampilan CLI memakai bilah status di bagian atas (jumlah dek, kartu, dan kartu
jatuh tempo) serta petunjuk singkat di bagian bawah. Pada terminal yang
mendukung, layar dibersihkan saat berpindah layar agar tampilan tetap fokus.

Tekan `?` pada menu utama, menu pengelolaan, atau daftar kartu untuk membuka
bantuan navigasi. Gunakan `0` atau `q` untuk kembali ke menu sebelumnya dan
`Enter` untuk memakai nilai default bila tersedia.

Daftar kartu ditampilkan 20 kartu per halaman. Ketik nomor pada kolom `No.` untuk
membuka detail atau memilih kartu untuk diperiksa/dihapus; nomor berlaku pada
halaman yang sedang terlihat. Gunakan `n`/`p` untuk berpindah halaman, `s` untuk
mencari (kata kunci kosong menghapus pencarian), dan `d` untuk menyalakan atau
mematikan filter kartu jatuh tempo. Jumlah hasil dan filter aktif ditampilkan
di atas daftar. Pada layar sempit, kolom tabel yang kurang penting disembunyikan
otomatis.

Pada prompt teks, ketik `:kembali` atau `:b` untuk membatalkan (awali dengan `\`
untuk memasukkan teks tersebut secara literal). Pada konfirmasi, pilih `y` untuk
ya, `n` untuk tidak, atau `0`/`q` untuk kembali. Di sesi belajar, masukkan `0`
sebelum melihat jawaban atau pada prompt penilaian untuk mengakhiri sesi.
Penilaian yang sudah diberikan tetap tersimpan, dan ringkasan sesi ditampilkan
saat sesi berakhir. Tekan `Ctrl+C` untuk keluar dengan rapi.

Untuk memasukkan sisi kartu dalam beberapa baris, ketik `:selesai` pada baris
tersendiri untuk menyelesaikan, atau `:kembali` untuk membuang isian kartu dan
kembali ke menu Kelola Kartu. Jika teks kartu memang berisi baris `:selesai`
atau `:kembali`, awali baris itu dengan `\`.

Saat membuat kartu dengan AI, jumlah kartu dibatasi 5–30 dan kegagalan memberi
pilihan untuk mencoba lagi dengan topik serta nama dek yang sama.

## Jadwal belajar

Kartu yang dinilai Ulangi akan langsung jatuh tempo. Namun, setiap sesi belajar
hanya menampilkan satu kali setiap kartu yang sudah jatuh tempo saat sesi
dimulai. Dengan begitu, sesi tetap memiliki akhir dan kartu tersebut dapat
dipelajari kembali di sesi berikutnya.
