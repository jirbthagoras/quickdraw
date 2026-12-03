# Quickdraw

Quickdraw adalah aplikasi kartu belajar yang menyimpan data secara lokal.
Aplikasi ini dibuat dengan Python, Typer, Rich, NiceGUI, dan TinyDB. Anda dapat
menggunakan antarmuka terminal atau antarmuka web lokal.

## Menjalankan aplikasi

Gunakan Python 3.11 atau yang lebih baru:

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python -m src.main
```

Untuk menggunakan antarmuka web, jalankan perintah berikut dari folder proyek:

```bash
python -m src.web_main
```

Quickdraw akan tersedia di `http://127.0.0.1:8080` dan hanya menerima koneksi
dari perangkat yang sama. CLI tetap tersedia melalui `python -m src.main`.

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
sisi depan yang sama persis akan dilewati. Pratinjau dibatasi hingga lima kartu
baru dan jumlah duplikat yang dilewati ditampilkan sebelum konfirmasi.

## Navigasi dan masukan

Daftar kartu ditampilkan 20 kartu per halaman. Ketik nomor pada kolom `No.` untuk
membuka detail atau memilih kartu untuk diperiksa/dihapus; nomor berlaku pada
halaman yang sedang terlihat. Gunakan `S` untuk mencari (kata kunci kosong
menghapus pencarian), `D` untuk menyalakan atau mematikan filter kartu jatuh
tempo, dan `Q` atau `0` untuk kembali. Jumlah hasil dan filter aktif ditampilkan
di atas daftar.

Gunakan `0` pada menu dan pemilih dek untuk kembali ke menu sebelumnya. Pada
prompt teks, ketik `:kembali` (atau `\:kembali` untuk memasukkan teks literal);
pada konfirmasi, pilih `B`. Di sesi belajar,
masukkan `0` sebelum melihat jawaban atau pada prompt penilaian untuk mengakhiri
sesi. Penilaian yang sudah diberikan tetap tersimpan.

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
