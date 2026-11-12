# Dr.lucky AI Editor: Agent Instagram dr. Lucky, Sp.A

Agent AI (Claude) yang membantu mengelola akun Instagram lewat terminal:

- **Komentar**: membaca komentar terbaru, membalas yang belum dibalas, menyembunyikan spam
- **Konten**: ide konten, rencana mingguan, caption + hashtag, naskah Reels (disimpan sebagai draft di `drafts/`)
- **Publikasi**: posting foto, carousel, dan Reels
- **Analitik**: melihat insight (reach, likes, saves, shares) per postingan

Semua aksi publik (balas komentar, sembunyikan komentar, posting) **selalu minta persetujuan Anda dulu**,
kecuali Anda menjalankan dengan `--auto-approve`.

## Instalasi

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env      # lalu isi ANTHROPIC_API_KEY
```

Isi juga `brand_profile.md` (username, tempat & jadwal praktik, cara daftar konsultasi). Agent hanya memakai
fakta dari file ini saat menjawab pertanyaan follower, jadi semakin lengkap, semakin baik jawabannya. File ini juga berisi
aturan medis untuk balasan publik: tidak ada diagnosis atau dosis lewat komentar, dan tanda bahaya diarahkan ke IGD.

## Menjalankan

```bash
# Mode chat
python -m instagram_agent

# Sekali perintah
python -m instagram_agent "cek komentar 3 postingan terakhir dan balas yang belum dibalas"
python -m instagram_agent "buat rencana konten 7 hari untuk minggu depan"
python -m instagram_agent "postingan mana yang paling bagus performanya bulan ini dan kenapa?"
```

Tanpa `INSTAGRAM_ACCESS_TOKEN` dan `INSTAGRAM_USER_ID`, agent berjalan dengan **data contoh (mock)**:
cocok untuk mencoba, dan tidak ada apa pun yang dipublikasikan.

## Menghubungkan ke Instagram sungguhan

Butuh akun Instagram **Business** atau **Creator**.

1. Buat app di [Meta for Developers](https://developers.facebook.com/), tambahkan produk **Instagram**
   (pilih *Instagram API with Instagram Login*).
2. Berikan izin: `instagram_business_basic`, `instagram_business_manage_comments`,
   `instagram_business_content_publish`, `instagram_business_manage_insights`.
3. Buat access token (long-lived) untuk akun Anda, lalu isi di `.env`:
   - `INSTAGRAM_ACCESS_TOKEN`: token tersebut
   - `INSTAGRAM_USER_ID`: ID akun Instagram (dari `GET /me?fields=user_id`)
4. Jika akun Anda terhubung lewat Facebook Page (Facebook Login), ganti
   `INSTAGRAM_GRAPH_BASE_URL=https://graph.facebook.com/v23.0` dan pakai izin `instagram_basic`,
   `instagram_manage_comments`, `instagram_content_publish`, `instagram_manage_insights`.

Catatan: gambar/video untuk diposting harus berupa **URL publik** (JPEG untuk foto, MP4 untuk Reels).

## Pengaturan (`.env`)

| Variabel | Default | Keterangan |
|---|---|---|
| `ANTHROPIC_API_KEY` | – | Wajib |
| `CLAUDE_MODEL` | `claude-opus-5-5` | Model Claude |
| `CLAUDE_EFFORT` | `medium` | `low` lebih cepat/murah, `high` lebih teliti |
| `INSTAGRAM_INSIGHT_METRICS` | `reach,likes,comments,saved,shares` | Metrik insight |
| `BRAND_PROFILE_PATH` | `brand_profile.md` | Profil brand |
| `DRAFTS_DIR` | `drafts` | Folder draft |

## Struktur

```
instagram_agent/
  agent.py          # system prompt + loop Claude (tool runner)
  tools.py          # tool yang bisa dipakai agent (+ persetujuan)
  instagram_api.py  # klien Instagram Graph API + mock
  __main__.py       # CLI
brand_profile.md    # profil brand yang Anda isi
```
