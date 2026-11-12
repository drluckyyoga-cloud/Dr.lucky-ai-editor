"""Command line entry point.

    python -m instagram_agent                      # chat interaktif
    python -m instagram_agent "balas komentar baru"  # satu perintah lalu selesai
    python -m instagram_agent --auto-approve "..."  # tanpa konfirmasi (hati-hati)
"""

from __future__ import annotations

import argparse
import sys

import anthropic
from dotenv import load_dotenv

from .agent import InstagramAgent


def terminal_approve(action: str) -> bool:
    print("\n" + "=" * 60)
    print("PERLU PERSETUJUAN:")
    print(action)
    print("=" * 60)
    while True:
        answer = input("Setujui? [y/n]: ").strip().lower()
        if answer in ("y", "ya", "yes"):
            return True
        if answer in ("n", "no", "tidak", "t"):
            return False


def main() -> int:
    load_dotenv()
    parser = argparse.ArgumentParser(prog="instagram_agent", description="Agent Instagram berbasis Claude")
    parser.add_argument("prompt", nargs="*", help="Perintah sekali jalan. Kosongkan untuk mode chat.")
    parser.add_argument("--auto-approve", action="store_true", help="Jalankan aksi publik tanpa konfirmasi.")
    args = parser.parse_args()

    approve = (lambda action: print(f"\n[auto-approve] {action}") or True) if args.auto_approve else terminal_approve
    agent = InstagramAgent(approve=approve, on_text=lambda t: print(f"\n🤖 {t}"))

    if agent.is_mock:
        print("⚠️  INSTAGRAM_ACCESS_TOKEN / INSTAGRAM_USER_ID belum diisi: memakai data contoh (mock), tidak ada yang dipublikasikan.")

    def run(prompt: str) -> None:
        try:
            agent.ask(prompt)
        except anthropic.AuthenticationError:
            print("❌ API key Claude tidak valid. Isi ANTHROPIC_API_KEY di file .env.")
            raise SystemExit(1)
        except anthropic.RateLimitError:
            print("⏳ Kena rate limit Claude API, coba lagi sebentar.")
        except anthropic.APIStatusError as e:
            print(f"❌ Error Claude API ({e.status_code}): {e.message}")
        except anthropic.APIConnectionError:
            print("❌ Tidak bisa terhubung ke Claude API. Cek koneksi internet.")
        except TypeError as e:
            if "authentication method" not in str(e):
                raise
            print("❌ ANTHROPIC_API_KEY belum diisi. Salin .env.example ke .env lalu isi key-nya.")
            raise SystemExit(1)

    if args.prompt:
        run(" ".join(args.prompt))
        return 0

    print("Agent Instagram siap. Ketik perintah (atau 'keluar').")
    print("Contoh: 'cek komentar terbaru dan balas yang belum dibalas', 'buat 7 ide konten minggu ini'")
    while True:
        try:
            prompt = input("\n👤 > ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            return 0
        if prompt.lower() in ("keluar", "exit", "quit"):
            return 0
        if prompt:
            run(prompt)


if __name__ == "__main__":
    sys.exit(main())
