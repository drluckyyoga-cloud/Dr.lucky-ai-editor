"""Small client for the Instagram Graph API, plus an offline mock for trying the agent.

Works with both Instagram API flavours:
  * Instagram Login   -> base https://graph.instagram.com/<version>
  * Facebook Login    -> base https://graph.facebook.com/<version>
The paths used below are the same on both.
"""

from __future__ import annotations

import time
from typing import Any

import requests

MEDIA_FIELDS = "id,caption,media_type,media_url,permalink,timestamp,like_count,comments_count"
COMMENT_FIELDS = "id,text,username,timestamp,like_count,replies{id,text,username,timestamp}"


class InstagramError(RuntimeError):
    pass


class InstagramClient:
    def __init__(self, access_token: str, user_id: str, base_url: str, timeout: float = 30.0):
        self.token = access_token
        self.user_id = user_id
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self.session = requests.Session()

    # -- low level ---------------------------------------------------------
    def _request(self, method: str, path: str, **params: Any) -> dict[str, Any]:
        params["access_token"] = self.token
        url = f"{self.base_url}/{path.lstrip('/')}"
        if method == "GET":
            resp = self.session.get(url, params=params, timeout=self.timeout)
        else:
            resp = self.session.post(url, data=params, timeout=self.timeout)
        try:
            data = resp.json()
        except ValueError:
            raise InstagramError(f"HTTP {resp.status_code}: {resp.text[:300]}") from None
        if resp.status_code >= 400 or "error" in data:
            err = data.get("error", {})
            raise InstagramError(
                f"HTTP {resp.status_code}: {err.get('message', data)} (code {err.get('code')})"
            )
        return data

    # -- read --------------------------------------------------------------
    def get_profile(self) -> dict[str, Any]:
        return self._request(
            "GET",
            self.user_id,
            fields="id,username,name,biography,followers_count,follows_count,media_count",
        )

    def list_media(self, limit: int = 10) -> list[dict[str, Any]]:
        return self._request("GET", f"{self.user_id}/media", fields=MEDIA_FIELDS, limit=limit).get("data", [])

    def get_comments(self, media_id: str, limit: int = 25) -> list[dict[str, Any]]:
        return self._request("GET", f"{media_id}/comments", fields=COMMENT_FIELDS, limit=limit).get("data", [])

    def get_media_insights(self, media_id: str, metrics: str) -> list[dict[str, Any]]:
        return self._request("GET", f"{media_id}/insights", metric=metrics).get("data", [])

    # -- write -------------------------------------------------------------
    def reply_to_comment(self, comment_id: str, message: str) -> dict[str, Any]:
        return self._request("POST", f"{comment_id}/replies", message=message)

    def hide_comment(self, comment_id: str, hide: bool = True) -> dict[str, Any]:
        return self._request("POST", comment_id, hide="true" if hide else "false")

    def _wait_until_ready(self, container_id: str, max_wait: float = 300.0) -> None:
        deadline = time.monotonic() + max_wait
        while True:
            status = self._request("GET", container_id, fields="status_code").get("status_code")
            if status in (None, "FINISHED"):
                return
            if status in ("ERROR", "EXPIRED"):
                raise InstagramError(f"Media container {container_id} failed with status {status}")
            if time.monotonic() > deadline:
                raise InstagramError(f"Media container {container_id} not ready after {max_wait:.0f}s")
            time.sleep(5)

    def _publish(self, container_id: str) -> dict[str, Any]:
        self._wait_until_ready(container_id)
        return self._request("POST", f"{self.user_id}/media_publish", creation_id=container_id)

    def publish_image(self, image_url: str, caption: str) -> dict[str, Any]:
        container = self._request("POST", f"{self.user_id}/media", image_url=image_url, caption=caption)
        return self._publish(container["id"])

    def publish_reel(self, video_url: str, caption: str) -> dict[str, Any]:
        container = self._request(
            "POST", f"{self.user_id}/media", media_type="REELS", video_url=video_url, caption=caption
        )
        return self._publish(container["id"])

    def publish_carousel(self, image_urls: list[str], caption: str) -> dict[str, Any]:
        children = [
            self._request("POST", f"{self.user_id}/media", image_url=url, is_carousel_item="true")["id"]
            for url in image_urls
        ]
        for child in children:
            self._wait_until_ready(child)
        container = self._request(
            "POST",
            f"{self.user_id}/media",
            media_type="CAROUSEL",
            children=",".join(children),
            caption=caption,
        )
        return self._publish(container["id"])


class MockInstagramClient:
    """Offline stand-in used when no Instagram token is configured. Writes are only printed."""

    def __init__(self) -> None:
        self._media = [
            {
                "id": "m1",
                "caption": "Anak demam, kapan harus ke dokter? Ini tanda bahayanya 🌡️",
                "media_type": "VIDEO",
                "permalink": "https://instagram.com/p/mock1",
                "timestamp": "2026-11-10T06:00:00+0000",
                "like_count": 312,
                "comments_count": 3,
            },
            {
                "id": "m2",
                "caption": "5 kesalahan umum saat memulai MPASI",
                "media_type": "CAROUSEL_ALBUM",
                "permalink": "https://instagram.com/p/mock2",
                "timestamp": "2026-11-07T12:00:00+0000",
                "like_count": 540,
                "comments_count": 2,
            },
        ]
        self._comments = {
            "m1": [
                {"id": "c1", "username": "mama.rina", "text": "Dok, anak saya 2 th demam 38,5 dari semalam, harus minum obat apa ya?", "timestamp": "2026-11-10T07:12:00+0000"},
                {"id": "c2", "username": "budi_s", "text": "Makasih dok, infonya jelas banget 🙏", "timestamp": "2026-11-10T08:30:00+0000"},
                {"id": "c3", "username": "promo4you", "text": "DM aku buat followers murah!!!", "timestamp": "2026-11-10T09:00:00+0000"},
            ],
            "m2": [
                {"id": "c4", "username": "bunda.sari", "text": "Kalau bayi 6 bulan nolak makan terus gimana dok?", "timestamp": "2026-11-08T10:00:00+0000"},
                {"id": "c5", "username": "andi", "text": "Dokter praktik di mana ya?", "timestamp": "2026-11-08T11:00:00+0000"},
            ],
        }

    def get_profile(self) -> dict[str, Any]:
        return {"id": "mock", "username": "mock_account", "name": "Mock Account", "followers_count": 12000, "follows_count": 300, "media_count": 2}

    def list_media(self, limit: int = 10) -> list[dict[str, Any]]:
        return self._media[:limit]

    def get_comments(self, media_id: str, limit: int = 25) -> list[dict[str, Any]]:
        return self._comments.get(media_id, [])[:limit]

    def get_media_insights(self, media_id: str, metrics: str) -> list[dict[str, Any]]:
        return [{"name": m, "values": [{"value": 100 + i * 37}]} for i, m in enumerate(metrics.split(","))]

    def reply_to_comment(self, comment_id: str, message: str) -> dict[str, Any]:
        return {"id": f"mock-reply-{comment_id}", "mock": True}

    def hide_comment(self, comment_id: str, hide: bool = True) -> dict[str, Any]:
        return {"success": True, "mock": True}

    def publish_image(self, image_url: str, caption: str) -> dict[str, Any]:
        return {"id": "mock-media-image", "mock": True}

    def publish_reel(self, video_url: str, caption: str) -> dict[str, Any]:
        return {"id": "mock-media-reel", "mock": True}

    def publish_carousel(self, image_urls: list[str], caption: str) -> dict[str, Any]:
        return {"id": "mock-media-carousel", "mock": True}
