import logging
import os
from datetime import datetime

from dotenv import load_dotenv
from flask import Flask, jsonify, request
from flask_cors import CORS

from ai_generator.generator import ContentGenerator, ContentGeneratorError
from analytics.analytics import (
    AnalyticsError,
    get_all_analytics,
    get_post_analytics,
    init_analytics_db,
    record_action,
)
from database.db import (
    DatabaseError,
    check_connection,
    delete_post,
    get_all_posts,
    get_post,
    init_db,
    save_post,
    update_post,
    update_status,
)
from drive_reader.reader import (
    DriveReader,
    DriveReaderError,
    UnsupportedFileTypeError,
)
from n8n_webhook.webhook import register_webhook_routes, webhook_bp
from platforms.facebook import post_to_facebook
from platforms.instagram import post_to_instagram
from platforms.linkedin import post_to_linkedin
from platforms.twitter import post_to_twitter
from scheduler.scheduler import parse_schedule_instruction, schedule_post

VALID_PLATFORMS = {"linkedin", "twitter", "instagram", "facebook"}

load_dotenv()

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s [%(name)s] %(message)s",
)
logger = logging.getLogger(__name__)

app = Flask(__name__)
CORS(app)

_reader = None
_generator = None


def get_reader() -> DriveReader:
    global _reader
    if _reader is None:
        _reader = DriveReader()
    return _reader


def get_generator() -> ContentGenerator:
    global _generator
    if _generator is None:
        _generator = ContentGenerator()
    return _generator


def scheduled_post_callback(post_id: int):
    try:
        logger.info("Scheduled time reached for post %s", post_id)
        post = get_post(post_id)
        if post and post.get("status") == "approved":
            update_status(post_id, "published")
    except Exception as exc:
        logger.exception("Scheduled callback failed for post %s: %s", post_id, exc)


def build_generate_response(file_id: str, instruction: str):
    try:
        scheduled_dt = parse_schedule_instruction(instruction)
        scheduled_time_str = (
            scheduled_dt.strftime("%Y-%m-%d %H:%M:%S") if scheduled_dt else None
        )

        drive_result = get_reader().read(file_id)
        file_name = drive_result["meta"]["name"]

        content = get_generator().generate(drive_result["text"], instruction)

        post_id = save_post(file_id, file_name, instruction, content)

        if scheduled_dt:
            update_post(
                post_id,
                {"scheduled_time": scheduled_time_str},
            )
            schedule_post(post_id, scheduled_dt, scheduled_post_callback)

        response_body = {
            "post_id": post_id,
            "file_name": file_name,
            "content": {
                "linkedin": content["linkedin"],
                "twitter": content["twitter"],
                "instagram": content["instagram"],
                "facebook": content["facebook"],
            },
            "scheduled_time": scheduled_time_str,
            "status": "pending",
        }
        return jsonify(response_body), 200

    except UnsupportedFileTypeError as exc:
        return jsonify({"error": "Unsupported file", "message": str(exc)}), 415
    except DriveReaderError as exc:
        message = str(exc)
        status = 404 if "not found" in message.lower() else 502
        return jsonify({"error": "Drive error", "message": message}), status
    except ContentGeneratorError as exc:
        return jsonify({"error": "Generation error", "message": str(exc)}), 502
    except DatabaseError as exc:
        return jsonify({"error": "Database error", "message": str(exc)}), 500
    except Exception as exc:
        logger.exception("Unexpected error during generation")
        return jsonify({"error": "Internal server error", "message": str(exc)}), 500


def build_status_update_response(post_id, status: str):
    """Update a post status. Used by /posts/*/approve|reject and n8n /webhook/n8n/status."""
    try:
        try:
            post_id = int(post_id)
        except (TypeError, ValueError):
            return (
                jsonify(
                    {
                        "error": "Validation error",
                        "message": "post_id must be an integer.",
                    }
                ),
                400,
            )

        if post_id < 1:
            return (
                jsonify(
                    {
                        "error": "Validation error",
                        "message": "post_id must be a positive integer.",
                    }
                ),
                400,
            )

        if status is None or not str(status).strip():
            return (
                jsonify(
                    {
                        "error": "Validation error",
                        "message": "status must be a non-empty string.",
                    }
                ),
                400,
            )

        status = str(status).strip().lower()

        updated = update_status(post_id, status)
        if updated is None:
            return (
                jsonify({"error": "Not found", "message": f"Post {post_id} not found."}),
                404,
            )

        return jsonify(updated), 200
    except DatabaseError as exc:
        return jsonify({"error": "Database error", "message": str(exc)}), 500
    except Exception as exc:
        logger.exception("Unexpected error updating status")
        return jsonify({"error": "Internal server error", "message": str(exc)}), 500


try:
    init_db()
    init_analytics_db()
    logger.info("Database and analytics initialized")
except (DatabaseError, AnalyticsError) as exc:
    logger.error("Database initialization failed: %s", exc)

register_webhook_routes(
    webhook_bp,
    generate_handler=lambda file_id, instruction: build_generate_response(
        file_id, instruction
    ),
    update_status_handler=build_status_update_response,
)
app.register_blueprint(webhook_bp)


@app.errorhandler(400)
def bad_request(error):
    return jsonify({"error": "Bad request", "message": str(error.description)}), 400


@app.errorhandler(404)
def not_found(error):
    return jsonify({"error": "Not found", "message": str(error.description)}), 404


@app.errorhandler(405)
def method_not_allowed(error):
    return jsonify({"error": "Method not allowed", "message": str(error.description)}), 405


@app.errorhandler(500)
def internal_error(error):
    return jsonify(
        {"error": "Internal server error", "message": "An unexpected error occurred."}
    ), 500


@app.route("/health", methods=["GET"])
def health():
    try:
        db_status = "connected" if check_connection() else "disconnected"
        return jsonify({"status": "running", "database": db_status}), 200
    except Exception as exc:
        return jsonify(
            {"status": "running", "database": "error", "message": str(exc)}
        ), 200


@app.route("/files", methods=["GET"])
def list_files():
    try:
        files = get_reader().list_root_files()
        return jsonify({"files": files}), 200
    except DriveReaderError as exc:
        logger.warning("Drive list error: %s", exc)
        return jsonify({"error": "Drive error", "message": str(exc)}), 502
    except Exception as exc:
        logger.exception("Unexpected error in /files")
        return jsonify({"error": "Internal server error", "message": str(exc)}), 500


@app.route("/generate", methods=["POST"])
def generate():
    try:
        if not request.is_json:
            return jsonify(
                {"error": "Invalid request", "message": "Request body must be JSON."}
            ), 400

        payload = request.get_json(silent=True)
        if not payload:
            return jsonify(
                {
                    "error": "Invalid request",
                    "message": "Request body must be a JSON object.",
                }
            ), 400

        file_id = payload.get("file_id")
        instruction = payload.get(
            "instruction", "Create engaging social media posts"
        )

        if not file_id or not str(file_id).strip():
            return jsonify(
                {"error": "Validation error", "message": "Field 'file_id' is required."}
            ), 400

        if instruction is not None and not isinstance(instruction, str):
            return jsonify(
                {
                    "error": "Validation error",
                    "message": "Field 'instruction' must be a string when provided.",
                }
            ), 400

        return build_generate_response(str(file_id).strip(), instruction)
    except Exception as exc:
        logger.exception("Unexpected error in /generate route")
        return jsonify({"error": "Internal server error", "message": str(exc)}), 500


@app.route("/posts", methods=["GET"])
def list_posts():
    try:
        posts = get_all_posts()
        return jsonify({"posts": posts}), 200
    except DatabaseError as exc:
        return jsonify({"error": "Database error", "message": str(exc)}), 500
    except Exception as exc:
        logger.exception("Unexpected error in GET /posts")
        return jsonify({"error": "Internal server error", "message": str(exc)}), 500


@app.route("/posts/<int:post_id>", methods=["GET"])
def get_single_post(post_id):
    try:
        post = get_post(post_id)
        if post is None:
            return jsonify(
                {"error": "Not found", "message": f"Post {post_id} not found."}
            ), 404
        return jsonify(post), 200
    except DatabaseError as exc:
        return jsonify({"error": "Database error", "message": str(exc)}), 500
    except Exception as exc:
        logger.exception("Unexpected error in GET /posts/<id>")
        return jsonify({"error": "Internal server error", "message": str(exc)}), 500


@app.route("/posts/<int:post_id>", methods=["PUT"])
def update_single_post(post_id):
    try:
        if not request.is_json:
            return jsonify(
                {"error": "Invalid request", "message": "Request body must be JSON."}
            ), 400

        payload = request.get_json(silent=True)
        if not payload:
            return jsonify(
                {
                    "error": "Invalid request",
                    "message": "Request body must be a JSON object.",
                }
            ), 400

        updated = update_post(post_id, payload)
        if updated is None:
            return jsonify(
                {"error": "Not found", "message": f"Post {post_id} not found."}
            ), 404
        return jsonify(updated), 200
    except DatabaseError as exc:
        return jsonify({"error": "Database error", "message": str(exc)}), 500
    except Exception as exc:
        logger.exception("Unexpected error in PUT /posts/<id>")
        return jsonify({"error": "Internal server error", "message": str(exc)}), 500


@app.route("/posts/<int:post_id>", methods=["DELETE"])
def remove_post(post_id):
    try:
        deleted = delete_post(post_id)
        if not deleted:
            return jsonify(
                {"error": "Not found", "message": f"Post {post_id} not found."}
            ), 404
        return jsonify({"success": True}), 200
    except DatabaseError as exc:
        return jsonify({"error": "Database error", "message": str(exc)}), 500
    except Exception as exc:
        logger.exception("Unexpected error in DELETE /posts/<id>")
        return jsonify({"error": "Internal server error", "message": str(exc)}), 500


@app.route("/posts/<int:post_id>/approve", methods=["PUT"])
def approve_post(post_id):
    try:
        response, status_code = build_status_update_response(post_id, "approved")
        return response, status_code
    except Exception as exc:
        logger.exception("Unexpected error in approve")
        return jsonify({"error": "Internal server error", "message": str(exc)}), 500


@app.route("/posts/<int:post_id>/reject", methods=["PUT"])
def reject_post(post_id):
    try:
        response, status_code = build_status_update_response(post_id, "rejected")
        return response, status_code
    except Exception as exc:
        logger.exception("Unexpected error in reject")
        return jsonify({"error": "Internal server error", "message": str(exc)}), 500


@app.route("/posts/<int:post_id>/publish", methods=["POST"])
def publish_post(post_id):
    try:
        if not request.is_json:
            return jsonify(
                {"error": "Invalid request", "message": "Request body must be JSON."}
            ), 400

        payload = request.get_json(silent=True) or {}
        platforms = payload.get("platforms", list(VALID_PLATFORMS))

        if not isinstance(platforms, list) or not platforms:
            return jsonify(
                {
                    "error": "Validation error",
                    "message": "platforms must be a non-empty array.",
                }
            ), 400

        normalized_platforms = []
        for platform in platforms:
            name = str(platform).strip().lower()
            if name not in VALID_PLATFORMS:
                return jsonify(
                    {
                        "error": "Validation error",
                        "message": f"Invalid platform: {platform}",
                    }
                ), 400
            normalized_platforms.append(name)

        post = get_post(post_id)
        if post is None:
            return jsonify(
                {"error": "Not found", "message": f"Post {post_id} not found."}
            ), 404

        linkedin_token = payload.get("linkedin_token")
        twitter_token = payload.get("twitter_token")
        instagram_token = payload.get("instagram_token")
        facebook_token = payload.get("facebook_token")
        instagram_account_id = payload.get("instagram_account_id")
        facebook_page_id = payload.get("facebook_page_id")
        image_url = payload.get("image_url")

        results = {}

        for platform in normalized_platforms:
            try:
                if platform == "linkedin":
                    results[platform] = post_to_linkedin(
                        post.get("linkedin", ""), linkedin_token
                    )
                elif platform == "twitter":
                    tweets = post.get("twitter") or []
                    tweet_text = (
                        tweets[0]
                        if isinstance(tweets, list) and tweets
                        else str(tweets)
                    )
                    results[platform] = post_to_twitter(tweet_text, twitter_token)
                elif platform == "instagram":
                    results[platform] = post_to_instagram(
                        post.get("instagram", ""),
                        image_url=image_url,
                        access_token=instagram_token,
                        instagram_account_id=instagram_account_id,
                    )
                elif platform == "facebook":
                    results[platform] = post_to_facebook(
                        post.get("facebook", ""),
                        access_token=facebook_token,
                        page_id=facebook_page_id,
                    )

                if results[platform].get("success"):
                    record_action(post_id, platform, "published", 1)
            except Exception as exc:
                logger.exception("Failed to publish to %s", platform)
                results[platform] = {"success": False, "error": str(exc)}

        update_status(post_id, "published")

        return jsonify(
            {
                "post_id": post_id,
                "results": results,
                "status": "published",
            }
        ), 200
    except AnalyticsError as exc:
        return jsonify({"error": "Analytics error", "message": str(exc)}), 500
    except DatabaseError as exc:
        return jsonify({"error": "Database error", "message": str(exc)}), 500
    except Exception as exc:
        logger.exception("Unexpected error in publish")
        return jsonify({"error": "Internal server error", "message": str(exc)}), 500


@app.route("/analytics", methods=["GET"])
def analytics_summary():
    try:
        return jsonify(get_all_analytics()), 200
    except AnalyticsError as exc:
        return jsonify({"error": "Analytics error", "message": str(exc)}), 500
    except Exception as exc:
        logger.exception("Unexpected error in GET /analytics")
        return jsonify({"error": "Internal server error", "message": str(exc)}), 500


@app.route("/analytics/<int:post_id>", methods=["GET"])
def analytics_for_post(post_id):
    try:
        post = get_post(post_id)
        if post is None:
            return jsonify(
                {"error": "Not found", "message": f"Post {post_id} not found."}
            ), 404
        data = get_post_analytics(post_id)
        data["post"] = post
        return jsonify(data), 200
    except AnalyticsError as exc:
        return jsonify({"error": "Analytics error", "message": str(exc)}), 500
    except Exception as exc:
        logger.exception("Unexpected error in GET /analytics/<id>")
        return jsonify({"error": "Internal server error", "message": str(exc)}), 500


@app.route("/analytics/record", methods=["POST"])
def analytics_record():
    try:
        if not request.is_json:
            return jsonify(
                {"error": "Invalid request", "message": "Request body must be JSON."}
            ), 400

        payload = request.get_json(silent=True)
        if not payload:
            return jsonify(
                {
                    "error": "Invalid request",
                    "message": "Request body must be a JSON object.",
                }
            ), 400

        post_id = payload.get("post_id")
        platform = payload.get("platform")
        action = payload.get("action")
        value = payload.get("value", 1)

        if post_id is None:
            return jsonify(
                {"error": "Validation error", "message": "post_id is required."}
            ), 400
        if not platform:
            return jsonify(
                {"error": "Validation error", "message": "platform is required."}
            ), 400
        if not action:
            return jsonify(
                {"error": "Validation error", "message": "action is required."}
            ), 400

        post = get_post(int(post_id))
        if post is None:
            return jsonify(
                {"error": "Not found", "message": f"Post {post_id} not found."}
            ), 404

        recorded = record_action(post_id, platform, action, value)
        return jsonify(recorded), 201
    except AnalyticsError as exc:
        return jsonify({"error": "Analytics error", "message": str(exc)}), 500
    except Exception as exc:
        logger.exception("Unexpected error in POST /analytics/record")
        return jsonify({"error": "Internal server error", "message": str(exc)}), 500


if __name__ == "__main__":
    port = int(os.getenv("PORT", "5000"))
    debug = os.getenv("FLASK_DEBUG", "false").lower() == "true"
    app.run(host="0.0.0.0", port=port, debug=debug)
