import logging
import os

import requests
from dotenv import load_dotenv

load_dotenv()

logger = logging.getLogger(__name__)

TWITTER_TWEETS_URL = "https://api.twitter.com/2/tweets"


def post_to_twitter(text: str, bearer_token: str | None = None) -> dict:
    """Publish a tweet via Twitter API v2, or return demo response."""
    try:
        content = (text or "").strip()
        if not content:
            return {"success": False, "error": "Tweet text is empty."}

        if len(content) > 280:
            return {
                "success": False,
                "error": f"Tweet exceeds 280 characters ({len(content)}).",
            }

        token = (bearer_token or os.getenv("TWITTER_BEARER_TOKEN") or "").strip()
        if not token:
            return {
                "success": True,
                "tweet_id": "demo_456",
                "url": "https://twitter.com/demo",
                "demo": True,
            }

        headers = {
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
        }
        response = requests.post(
            TWITTER_TWEETS_URL,
            headers=headers,
            json={"text": content},
            timeout=30,
        )

        if response.status_code not in (200, 201):
            return {
                "success": False,
                "error": f"Twitter API error ({response.status_code}): {response.text}",
            }

        data = response.json()
        tweet_id = data.get("data", {}).get("id", "")
        return {
            "success": True,
            "tweet_id": tweet_id,
            "url": f"https://twitter.com/i/web/status/{tweet_id}",
            "demo": False,
        }
    except requests.RequestException as exc:
        logger.exception("Twitter request failed")
        return {"success": False, "error": str(exc)}
    except Exception as exc:
        logger.exception("Twitter post failed")
        return {"success": False, "error": str(exc)}
