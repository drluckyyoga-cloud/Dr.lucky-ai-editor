"""Tools the agent can call. Anything that changes the Instagram account asks for approval first."""

from __future__ import annotations

import json
import re
from datetime import datetime
from pathlib import Path
from typing import Callable

from anthropic import beta_tool

from .instagram_api import InstagramError

ApproveFn = Callable[[str], bool]


def _json(data: object) -> str:
    return json.dumps(data, ensure_ascii=False, indent=2)


def build_tools(ig, approve: ApproveFn, drafts_dir: Path, insight_metrics: str):
    """Create the tool list bound to an Instagram client and an approval callback."""

    def guarded(action: str, fn: Callable[[], dict]) -> str:
        if not approve(action):
            return "Ditolak oleh pengguna. Jangan ulangi aksi ini kecuali pengguna memintanya lagi."
        try:
            return _json({"ok": True, "result": fn()})
        except InstagramError as e:
            return _json({"ok": False, "error": str(e)})

    def safe_read(fn: Callable[[], object]) -> str:
        try:
            return _json(fn())
        except InstagramError as e:
            return _json({"error": str(e)})

    @beta_tool
    def get_profile() -> str:
        """Get the Instagram account profile: username, bio, follower count, and number of posts."""
        return safe_read(ig.get_profile)

    @beta_tool
    def list_recent_media(limit: int = 10) -> str:
        """List the account's most recent posts with caption, type, permalink, timestamp, likes, and comment count.

        Args:
            limit: How many posts to return (1-50).
        """
        return safe_read(lambda: ig.list_media(max(1, min(limit, 50))))

    @beta_tool
    def get_comments(media_id: str, limit: int = 25) -> str:
        """Get comments (and their existing replies) on a post. Check replies before answering a comment so you don't reply twice.

        Args:
            media_id: The post ID from list_recent_media.
            limit: Maximum number of comments to return.
        """
        return safe_read(lambda: ig.get_comments(media_id, max(1, min(limit, 100))))

    @beta_tool
    def get_media_insights(media_id: str) -> str:
        """Get performance insights (reach, likes, saves, shares, etc.) for one post.

        Args:
            media_id: The post ID from list_recent_media.
        """
        return safe_read(lambda: ig.get_media_insights(media_id, insight_metrics))

    @beta_tool
    def reply_to_comment(comment_id: str, message: str) -> str:
        """Publicly reply to a comment. Requires user approval. Write as the account owner, in the commenter's language.

        Args:
            comment_id: The comment ID from get_comments.
            message: The reply text.
        """
        return guarded(
            f"Balas komentar {comment_id}:\n  {message}",
            lambda: ig.reply_to_comment(comment_id, message),
        )

    @beta_tool
    def hide_comment(comment_id: str, reason: str) -> str:
        """Hide a spam or abusive comment from public view. Requires user approval.

        Args:
            comment_id: The comment ID from get_comments.
            reason: Short reason shown to the user when asking for approval.
        """
        return guarded(f"Sembunyikan komentar {comment_id} (alasan: {reason})", lambda: ig.hide_comment(comment_id))

    @beta_tool
    def publish_image_post(image_url: str, caption: str) -> str:
        """Publish a single-image feed post. Requires user approval. The image must be a public JPEG URL.

        Args:
            image_url: Publicly reachable JPEG URL.
            caption: Full caption including hashtags.
        """
        return guarded(
            f"Publikasikan FOTO\n  gambar: {image_url}\n  caption:\n{caption}",
            lambda: ig.publish_image(image_url, caption),
        )

    @beta_tool
    def publish_carousel_post(image_urls: list[str], caption: str) -> str:
        """Publish a carousel post of 2-10 images. Requires user approval. Images must be public JPEG URLs.

        Args:
            image_urls: 2 to 10 publicly reachable JPEG URLs, in display order.
            caption: Full caption including hashtags.
        """
        if not 2 <= len(image_urls) <= 10:
            return _json({"ok": False, "error": "Carousel butuh 2-10 gambar."})
        return guarded(
            "Publikasikan CAROUSEL\n  gambar:\n    " + "\n    ".join(image_urls) + f"\n  caption:\n{caption}",
            lambda: ig.publish_carousel(image_urls, caption),
        )

    @beta_tool
    def publish_reel(video_url: str, caption: str) -> str:
        """Publish a Reel. Requires user approval. The video must be a public MP4 URL.

        Args:
            video_url: Publicly reachable MP4 URL.
            caption: Full caption including hashtags.
        """
        return guarded(
            f"Publikasikan REEL\n  video: {video_url}\n  caption:\n{caption}",
            lambda: ig.publish_reel(video_url, caption),
        )

    @beta_tool
    def save_draft(title: str, content: str) -> str:
        """Save a caption, content idea, script, or content plan as a Markdown draft file for later review.

        Args:
            title: Short title, used in the file name.
            content: Markdown content of the draft.
        """
        drafts_dir.mkdir(parents=True, exist_ok=True)
        slug = re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")[:60] or "draft"
        path = drafts_dir / f"{datetime.now():%Y%m%d-%H%M%S}-{slug}.md"
        path.write_text(f"# {title}\n\n{content}\n", encoding="utf-8")
        return f"Draft disimpan di {path}"

    @beta_tool
    def list_drafts() -> str:
        """List saved drafts with their first lines."""
        if not drafts_dir.exists():
            return "Belum ada draft."
        items = []
        for p in sorted(drafts_dir.glob("*.md")):
            items.append({"file": p.name, "preview": p.read_text(encoding="utf-8")[:200]})
        return _json(items) if items else "Belum ada draft."

    @beta_tool
    def read_draft(file_name: str) -> str:
        """Read the full content of a saved draft.

        Args:
            file_name: File name as returned by list_drafts.
        """
        path = (drafts_dir / file_name).resolve()
        if path.parent != drafts_dir.resolve() or not path.exists():
            return "Draft tidak ditemukan."
        return path.read_text(encoding="utf-8")

    return [
        get_profile,
        list_recent_media,
        get_comments,
        get_media_insights,
        reply_to_comment,
        hide_comment,
        publish_image_post,
        publish_carousel_post,
        publish_reel,
        save_draft,
        list_drafts,
        read_draft,
    ]
