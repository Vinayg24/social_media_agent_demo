import logging
import os

import requests
from dotenv import load_dotenv

load_dotenv()

logger = logging.getLogger(__name__)

GRAPH_API_BASE = "https://graph.facebook.com/v19.0"


def post_to_instagram(
    text: str,
    image_url: str | None = None,
    access_token: str | None = None,
    instagram_account_id: str | None = None,
) -> dict:
    """Publish to Instagram via Meta Graph API, or return demo response."""
    try:
        caption = (text or "").strip()
        if not caption:
            return {"success": False, "error": "Instagram caption is empty."}

        token = (access_token or os.getenv("INSTAGRAM_ACCESS_TOKEN") or "").strip()
        account_id = (
            instagram_account_id or os.getenv("INSTAGRAM_ACCOUNT_ID") or ""
        ).strip()
        image = (image_url or os.getenv("INSTAGRAM_IMAGE_URL") or "").strip()

        if not token or not account_id:
            return {
                "success": True,
                "post_id": "demo_instagram_789",
                "url": "https://instagram.com/demo",
                "demo": True,
            }

        if not image:
            return {
                "success": False,
                "error": "image_url is required for Instagram live posting.",
            }

        create_url = f"{GRAPH_API_BASE}/{account_id}/media"
        create_params = {
            "image_url": image,
            "caption": caption,
            "access_token": token,
        }
        create_response = requests.post(
            create_url, params=create_params, timeout=30
        )
        if create_response.status_code not in (200, 201):
            return {
                "success": False,
                "error": f"Instagram media create failed: {create_response.text}",
            }

        creation_id = create_response.json().get("id")
        if not creation_id:
            return {"success": False, "error": "Instagram did not return a creation id."}

        publish_url = f"{GRAPH_API_BASE}/{account_id}/media_publish"
        publish_params = {
            "creation_id": creation_id,
            "access_token": token,
        }
        publish_response = requests.post(
            publish_url, params=publish_params, timeout=30
        )
        if publish_response.status_code not in (200, 201):
            return {
                "success": False,
                "error": f"Instagram publish failed: {publish_response.text}",
            }

        post_id = publish_response.json().get("id", creation_id)
        return {
            "success": True,
            "post_id": post_id,
            "url": f"https://www.instagram.com/p/{post_id}",
            "demo": False,
        }
    except requests.RequestException as exc:
        logger.exception("Instagram request failed")
        return {"success": False, "error": str(exc)}
    except Exception as exc:
        logger.exception("Instagram post failed")
        return {"success": False, "error": str(exc)}
