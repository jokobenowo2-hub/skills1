# Episode 01 — Pengantar Ushul Fiqih

Render video edukasi vertikal 9:16 dari voice-over MP3 menggunakan FFmpeg di GitHub Actions.

## Gaya
- Cinematic educational explainer: navy gelap, aksen emas, tipografi bersih.
- Visual berupa kartu konsep dan kata kunci; bukan subtitle otomatis.
- Audio asli dipertahankan. Tidak ada musik tambahan agar narasi tetap jelas.
- Durasi video mengikuti durasi audio.

## Menambahkan audio
Unggah file voice-over ke path **`media/episode-01.mp3`** pada branch `main`.
Workflow akan otomatis berjalan setelah file tersebut masuk.

## Hasil render
Buka tab **Actions → Render Episode 01 → Artifacts** dan unduh `episode-01-video`.
Workflow juga bisa dijalankan manual melalui **Actions → Render Episode 01 → Run workflow** setelah audio tersedia.

## Catatan
Skill `video-script` dipakai untuk memetakan janji dan alur cerita; `caption-styles` dipakai sebagai panduan keterbacaan dan safe area. Karena belum ada word-level timestamps, render ini memakai kartu konsep, bukan subtitle kata-per-kata yang diklaim sinkron.
