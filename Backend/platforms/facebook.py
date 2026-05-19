import logging
import os

import requests
from dotenv import load_dotenv

load_dotenv()

logger = logging.getLogger(__name__)

GRAPH_API_BASE = "https://graph.facebook.com/v19.0"


def post_to_facebook(
    text: str,
    access_token: str | None = None,
    page_id: str | None = None,
) -> dict:
    """Publish to a Facebook Page via Meta Graph API, or return demo response."""
    try:
        message = (text or "").strip()
        if not message:
            return {"success": False, "error": "Facebook post text is empty."}

        token = (access_token or os.getenv("FACEBOOK_ACCESS_TOKEN") or "").strip()
        fb_page_id = (page_id or os.getenv("FACEBOOK_PAGE_ID") or "").strip()

        if not token or not fb_page_id:
            return {
                "success": True,
                "post_id": "demo_facebook_321",
                "url": "https://facebook.com/demo",
                "demo": True,
            }

        url = f"{GRAPH_API_BASE}/{fb_page_id}/feed"
        response = requests.post(
            url,
            params={"message": message, "access_token": token},
            timeout=30,
        )

        if response.status_code not in (200, 201):
            return {
                "success": False,
                "error": f"Facebook API error ({response.status_code}): {response.text}",
            }

        post_id = response.json().get("id", "")
        return {
            "success": True,
            "post_id": post_id,
            "url": f"https://www.facebook.com/{post_id}",
            "demo": False,
        }
    except requests.RequestException as exc:
        logger.exception("Facebook request failed")
        return {"success": False, "error": str(exc)}
    except Exception as exc:
        logger.exception("Facebook post failed")
        return {"success": False, "error": str(exc)}
