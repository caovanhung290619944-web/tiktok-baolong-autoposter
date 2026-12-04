from __future__ import annotations

import mimetypes
from pathlib import Path
from typing import Any

import requests

ZERNIO_BASE_URL = "https://zernio.com/api/v1"


class ZernioClient:
    def __init__(self, api_key: str, account_id: str) -> None:
        if not api_key:
            raise ValueError("Thiếu ZERNIO_API_KEY.")
        if not account_id:
            raise ValueError("Thiếu ZERNIO_ACCOUNT_ID.")
        self.api_key = api_key.strip()
        self.account_id = account_id.strip()
        self.headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }

    def presign_and_upload(self, file_path: Path) -> str:
        """Upload a local image or video to Zernio media storage and return its publicUrl."""
        suffix = file_path.suffix.lower()
        mime_map = {
            ".jpg": "image/jpeg",
            ".jpeg": "image/jpeg",
            ".png": "image/png",
            ".webp": "image/webp",
            ".mp4": "video/mp4",
            ".mov": "video/quicktime",
            ".webm": "video/webm",
        }
        content_type = mime_map.get(suffix) or mimetypes.guess_type(str(file_path))[0] or "image/jpeg"
        file_size = file_path.stat().st_size

        resp = requests.post(
            f"{ZERNIO_BASE_URL}/media/presign",
            headers=self.headers,
            json={
                "filename": file_path.name,
                "contentType": content_type,
                "size": file_size,
            },
            timeout=30,
        )
        if resp.status_code not in (200, 201):
            raise RuntimeError(f"Zernio presign lỗi HTTP {resp.status_code}: {resp.text[:300]}")

        data = resp.json()
        upload_url = data.get("uploadUrl")
        public_url = data.get("publicUrl")
        if not upload_url or not public_url:
            raise RuntimeError(f"Zernio presign thiếu uploadUrl/publicUrl: {data}")

        with open(file_path, "rb") as f:
            put_resp = requests.put(
                upload_url,
                data=f,
                headers={"Content-Type": content_type},
                timeout=180,
            )
        if put_resp.status_code not in (200, 201, 204):
            raise RuntimeError(f"Upload file lên Zernio thất bại HTTP {put_resp.status_code}: {put_resp.text[:300]}")

        return str(public_url)

    def resolve_privacy_level(self, media_type: str = "video") -> str:
        """Query TikTok creator-info to verify allowed privacy_level (prefer PUBLIC_TO_EVERYONE)."""
        try:
            resp = requests.get(
                f"{ZERNIO_BASE_URL}/accounts/{self.account_id}/tiktok/creator-info",
                headers={"Authorization": f"Bearer {self.api_key}"},
                params={"mediaType": media_type},
                timeout=20,
            )
            if resp.status_code == 200:
                info = resp.json()
                options = info.get("privacyLevelOptions") or info.get("privacy_level_options") or []
                if isinstance(options, list) and options:
                    if "PUBLIC_TO_EVERYONE" in options:
                        return "PUBLIC_TO_EVERYONE"
                    return str(options[0])
        except Exception as exc:
            print(f"[WARN] Không lấy được creator-info ({exc}), mặc định PUBLIC_TO_EVERYONE.", flush=True)
        return "PUBLIC_TO_EVERYONE"

    def publish_tiktok_carousel(
        self,
        slide_paths: list[Path],
        photo_title: str,
        caption: str,
        is_draft: bool = False,
    ) -> dict[str, Any]:
        public_urls = [self.presign_and_upload(p) for p in slide_paths]
        privacy = self.resolve_privacy_level(media_type="photo")

        payload: dict[str, Any] = {
            "content": photo_title[:90],
            "mediaItems": [{"type": "image", "url": u} for u in public_urls],
            "platforms": [{"platform": "tiktok", "accountId": self.account_id}],
            "tiktokSettings": {
                "media_type": "photo",
                "photo_cover_index": 0,
                "description": caption[:4000],
                "auto_add_music": True,
                "privacy_level": privacy,
                "allow_comment": True,
                "content_preview_confirmed": True,
                "express_consent_given": True,
                "draft": is_draft,
            },
        }
        if is_draft:
            payload["isDraft"] = True
        else:
            payload["publishNow"] = True

        resp = requests.post(
            f"{ZERNIO_BASE_URL}/posts",
            headers=self.headers,
            json=payload,
            timeout=60,
        )
        if resp.status_code not in (200, 201):
            raise RuntimeError(f"Đăng ảnh cuộn TikTok lỗi HTTP {resp.status_code}: {resp.text[:400]}")
        return resp.json()

    def publish_tiktok_video(
        self,
        video_path: Path,
        caption: str,
        is_draft: bool = False,
    ) -> dict[str, Any]:
        public_url = self.presign_and_upload(video_path)
        privacy = self.resolve_privacy_level(media_type="video")

        payload: dict[str, Any] = {
            "content": caption[:2200],
            "mediaItems": [{"type": "video", "url": public_url}],
            "platforms": [{"platform": "tiktok", "accountId": self.account_id}],
            "tiktokSettings": {
                "media_type": "video",
                "privacy_level": privacy,
                "allow_comment": True,
                "allow_duet": True,
                "allow_stitch": True,
                "content_preview_confirmed": True,
                "express_consent_given": True,
                "video_cover_timestamp_ms": 1000,
                "draft": is_draft,
            },
        }
        if is_draft:
            payload["isDraft"] = True
        else:
            payload["publishNow"] = True

        resp = requests.post(
            f"{ZERNIO_BASE_URL}/posts",
            headers=self.headers,
            json=payload,
            timeout=90,
        )
        if resp.status_code not in (200, 201):
            raise RuntimeError(f"Đăng video TikTok lỗi HTTP {resp.status_code}: {resp.text[:400]}")
        return resp.json()
