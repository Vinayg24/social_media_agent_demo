import json
import os
import re

from dotenv import load_dotenv
from groq import Groq

load_dotenv()

MODEL_NAME = "llama-3.3-70b-versatile"
MAX_CONTENT_CHARS = 12000


class ContentGeneratorError(Exception):
    """Raised when AI content generation fails."""


class ContentGenerator:
    def __init__(self):
        api_key = os.getenv("GROQ_API_KEY")
        if not api_key or not api_key.strip():
            raise ContentGeneratorError(
                "GROQ_API_KEY is missing. Add it to your .env file."
            )
        self.client = Groq(api_key=api_key.strip())

    def generate(self, file_text: str, instruction: str) -> dict:
        try:
            if not file_text or not file_text.strip():
                raise ContentGeneratorError(
                    "File content is empty; cannot generate posts."
                )

            user_instruction = (
                instruction or "Create engaging social media posts"
            ).strip()
            truncated_text = file_text[:MAX_CONTENT_CHARS]

            prompt = f"""You are a senior social media strategist.

INSTRUCTION:
{user_instruction}

SOURCE DOCUMENT:
{truncated_text}

Use exactly this JSON schema:
{{
  "linkedin": "string",
  "twitter": ["string", "string", "string"],
  "instagram": "string",
  "facebook": "string"
}}"""

            response = self.client.chat.completions.create(
                model=MODEL_NAME,
                messages=[
                    {
                        "role": "system",
                        "content": (
                            "You output only valid JSON objects. "
                            "Never wrap JSON in markdown. "
                            "Keys must be: linkedin, twitter, instagram, facebook."
                        ),
                    },
                    {"role": "user", "content": prompt},
                ],
                temperature=0.7,
                max_tokens=2000,
            )

            raw_text = response.choices[0].message.content.strip()
            parsed = self._parse_json(raw_text)
            return self._validate_payload(parsed)

        except ContentGeneratorError:
            raise
        except Exception as exc:
            raise ContentGeneratorError(f"Groq API error: {exc}") from exc

    def _parse_json(self, raw_text: str) -> dict:
        cleaned = raw_text.strip()
        if cleaned.startswith("```"):
            cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned, flags=re.IGNORECASE)
            cleaned = re.sub(r"\s*```$", "", cleaned)

        try:
            return json.loads(cleaned)
        except json.JSONDecodeError as first_error:
            match = re.search(r"\{.*\}", cleaned, flags=re.DOTALL)
            if not match:
                raise ContentGeneratorError(
                    f"Model did not return valid JSON: {first_error}"
                ) from first_error
            try:
                return json.loads(match.group(0))
            except json.JSONDecodeError as second_error:
                raise ContentGeneratorError(
                    f"Model did not return valid JSON: {second_error}"
                ) from second_error

    def _validate_payload(self, payload: dict) -> dict:
        if not isinstance(payload, dict):
            raise ContentGeneratorError("Response must be a JSON object.")

        linkedin = payload.get("linkedin")
        twitter = payload.get("twitter")
        instagram = payload.get("instagram")
        facebook = payload.get("facebook")

        if not isinstance(linkedin, str) or not linkedin.strip():
            raise ContentGeneratorError("Missing valid 'linkedin' string.")

        if not isinstance(twitter, list) or not twitter:
            raise ContentGeneratorError("Missing valid 'twitter' array.")

        if not isinstance(instagram, str) or not instagram.strip():
            raise ContentGeneratorError("Missing valid 'instagram' string.")

        if not isinstance(facebook, str) or not facebook.strip():
            raise ContentGeneratorError("Missing valid 'facebook' string.")

        tweets = []
        for index, tweet in enumerate(twitter, start=1):
            if not isinstance(tweet, str) or not tweet.strip():
                raise ContentGeneratorError(f"Tweet #{index} must be a non-empty string.")
            text = tweet.strip()
            if len(text) > 280:
                raise ContentGeneratorError(
                    f"Tweet #{index} exceeds 280 characters ({len(text)})."
                )
            tweets.append(text)

        return {
            "linkedin": linkedin.strip(),
            "twitter": tweets,
            "instagram": instagram.strip(),
            "facebook": facebook.strip(),
        }
