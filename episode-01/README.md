# Episode 01 — Pengantar Ushul Fiqih (Al-Waraqat)

Render video edukasi vertikal 9:16 (`1080x1920`, `30 fps`) langsung di GitHub Actions tanpa API key berbayar.

## Skill yang digunakan
- `video-script` — struktur naskah edukasi (*question ladder* → definisi → analogi → teaser Episode 2).
- `caption-styles` — subtitle sinkron dengan safe box vertikal 9:16, kontras tinggi, plus deliverable `.srt`.
- `kinetic-type-art` & `short-form-ffmpeg-cookbook` — komposisi visual edukasi, transisi halus, dan ekspor H.264/AAC siap unggah.

## Gaya Visual
- Tema editorial edukasi Islam: navy gelap (`#0B1726`), kartu biru tua (`#13263E`), aksen emas (`#C9A45C` / `#F4E7C8`), pola geometris halus.
- Diagram konsep teranimasi untuk setiap segmen:
  1. **Hook**: label *Wajib / Sunnah / Haram*
  2. **Ashl & Far'**: diagram fondasi dan cabang (Imam al-Juwaini, *Al-Waraqat*)
  3. **Fiqih**: hasil hukum syariat (*Shalat 5 Waktu, Zakat, Jual Beli*)
  4. **Ushul Fiqih**: alur *Dalil → Metode → Hukum*
  5. **Analogi**: perbandingan *Masakan Jadi* vs *Resep & Takaran Bumbu*
  6. **Teaser**: *Episode 02 — Tujuh Pembagian Hukum Syariat*
- Progress bar di bagian atas dan subtitle frase yang mengikuti narasi.

## Voice-over
- Secara default, GitHub Actions membuat voice-over Bahasa Indonesia otomatis menggunakan **`edge-tts`** (`id-ID-ArdiNeural`) beserta *word timestamps* untuk subtitle sinkron dan file `episode-01.srt`.
- Jika ingin memakai rekaman sendiri, unggah ke **`media/episode-01.mp3`** pada branch `main` — workflow akan memprioritaskan file tersebut.

## Hasil render
Buka tab **Actions → Render Episode 01 → Artifacts** lalu unduh **`episode-01-video`** (berisi `episode-01.mp4` dan `episode-01.srt`).
Workflow juga dapat dijalankan ulang manual melalui **Actions → Render Episode 01 → Run workflow**.
