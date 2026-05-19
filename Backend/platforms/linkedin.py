import logging
import os

import requests
from dotenv import load_dotenv

load_dotenv()

logger = logging.getLogger(__name__)

LINKEDIN_MAX_CHARS = 3000
LINKEDIN_UGC_URL = "https://api.linkedin.com/v2/ugcPosts"


def validate_linkedin_post(post: str) -> dict:
    """Return validation metadata for a LinkedIn post body."""
    text = (post or "").strip()
    word_count = len(text.split()) if text else 0
    warnings = []

    if not text:
        return {
            "valid": False,
            "char_count": 0,
            "word_count": 0,
            "warnings": ["Post is empty."],
        }

    if len(text) > LINKEDIN_MAX_CHARS:
        warnings.append(
            f"Post exceeds LinkedIn limit ({len(text)}/{LINKEDIN_MAX_CHARS} characters)."
        )

    return {
        "valid": len(text) <= LINKEDIN_MAX_CHARS,
        "char_count": len(text),
        "word_count": word_count,
        "warnings": warnings,
    }


def post_to_linkedin(text: str, access_token: str | None = None) -> dict:
    """Publish a text post to LinkedIn via UGC Posts API, or return demo response."""
    try:
        content = (text or "").strip()
        if not content:
            return {"success": False, "error": "Post text is empty."}

        token = (access_token or os.getenv("LINKEDIN_ACCESS_TOKEN") or "").strip()
        if not token:
            return {
                "success": True,
                "post_id": "demo_123",
                "url": "https://linkedin.com/demo",
                "demo": True,
            }

        author_urn = os.getenv("LINKEDIN_AUTHOR_URN", "").strip()
        if not author_urn:
            return {
                "success": False,
                "error": "LINKEDIN_AUTHOR_URN is required for live posting.",
            }

        headers = {
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "X-Restli-Protocol-Version": "2.0.0",
        }
        body = {
            "author": author_urn,
            "lifecycleState": "PUBLISHED",
            "specificContent": {
                "com.linkedin.ugc.ShareContent": {
                    "shareCommentary": {"text": content},
                    "shareMediaCategory": "NONE",
                }
            },
            "visibility": {
                "com.linkedin.ugc.MemberNetworkVisibility": "PUBLIC"
            },
        }

        response = requests.post(
            LINKEDIN_UGC_URL,
            headers=headers,
            json=body,
            timeout=30,
        )

        if response.status_code not in (200, 201):
            return {
                "success": False,
                "error": f"LinkedIn API error ({response.status_code}): {response.text}",
            }

        post_id = response.headers.get("x-restli-id") or response.json().get("id", "")
        return {
            "success": True,
            "post_id": post_id,
            "url": f"https://www.linkedin.com/feed/update/{post_id}",
            "demo": False,
        }
    except requests.RequestException as exc:
        logger.exception("LinkedIn request failed")
        return {"success": False, "error": str(exc)}
    except Exception as exc:
        logger.exception("LinkedIn post failed")
        return {"success": False, "error": str(exc)}
