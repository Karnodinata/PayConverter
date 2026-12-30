# PayConvert

Converter dokumen segala format yang gw bikin sendiri buat laptop ini, daripada harus bolak-balik buka web converter online (macam iLovePDF dll) yang banyak iklan, ada limit harian, atau aplikasi gak jelas yang bikin was-was soal privasi file. Mending bikin sendiri yekan—100% offline, tanpa internet, tanpa iklan, UI-nya juga bebas gw atur sesuai selera (**Hand-Drawn Brutalism** pake font `Press Start 2P`, warna krem, putih, oranye terang, dan abu-abu).

## Fitur & Format yang Didukung

- **PDF** -> `DOCX`, `TXT`, `MD`, `HTML`, `XLSX`, `CSV`, `PNG`, `JPG`, `WEBP`
- **Word & Teks** (`DOCX`, `DOC`, `RTF`, `ODT`, `TXT`, `MD`, `HTML`) -> `PDF`, `DOCX`, `TXT`, `MD`, `HTML`, `RTF`, `ODT`
- **Spreadsheet & Data** (`XLSX`, `XLS`, `CSV`, `TSV`, `JSON`) -> `PDF`, `XLSX`, `CSV`, `TSV`, `JSON`, `HTML`, `MD`
- **Presentasi** (`PPTX`, `PPT`) -> `PDF`, `PNG`, `JPG`, `MD`, `TXT`
- **Gambar** (`PNG`, `JPG`, `JPEG`, `WEBP`, `BMP`, `TIFF`) -> `PDF`, `DOCX`, `PNG`, `JPG`, `WEBP`, `BMP`, `ICO`
- **Perkakas Ekstra PDF**:
  - **Gabung PDF**: Gabungin beberapa PDF dan/atau gambar jadi satu PDF, bisa atur urutannya juga.
  - **Pecah PDF**: Ambil halaman tertentu (misal `1-3, 5`) atau pecah semua halaman jadi file terpisah.
  - **Kompres PDF**: Perkecil ukuran file PDF secara lokal.

## Cara Jalanin & Install di Windows

- **Jalanin langsung dari source:**
  ```powershell
  .\.venv\Scripts\python.exe run_payconvert.py
  ```
- **Build `.exe` baru (PyInstaller):**
  ```powershell
  .\.venv\Scripts\python.exe scripts\build_exe.py
  ```
- **Install ke Windows (Desktop, Start Menu, & Installed Apps):**
  Klik dua kali `Install-PayConvert.cmd` atau jalanin:
  ```powershell
  .\.venv\Scripts\python.exe scripts\install_windows.py
  ```
