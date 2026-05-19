import logging
from flask import Blueprint, jsonify, request

logger = logging.getLogger(__name__)

webhook_bp = Blueprint("n8n_webhook", __name__, url_prefix="/webhook/n8n")


def register_webhook_routes(blueprint, generate_handler, update_status_handler):

    @blueprint.route("/generate", methods=["POST"])
    def n8n_generate():
        try:
            payload = request.get_json(force=True, silent=True) or {}
            file_id = payload.get("file_id")
            instruction = payload.get("instruction", "Create engaging social media posts")

            if not file_id:
                return jsonify({"error": "Validation error", "message": "file_id is required"}), 400

            response, status_code = generate_handler(str(file_id).strip(), instruction)
            return response, status_code

        except Exception as exc:
            logger.exception("Unexpected error in n8n generate webhook")
            return jsonify({"error": "Internal server error", "message": str(exc)}), 500

    @blueprint.route("/status", methods=["POST"])
    def n8n_status():
        try:
            payload = request.get_json(force=True, silent=True) or {}
            post_id = payload.get("post_id")
            status = payload.get("status")

            if post_id is None:
                return jsonify({"error": "Validation error", "message": "post_id is required"}), 400

            if not status:
                return jsonify({"error": "Validation error", "message": "status is required"}), 400

            try:
                post_id = int(post_id)
            except (ValueError, TypeError):
                return jsonify({"error": "Validation error", "message": "post_id must be integer"}), 400

            response, status_code = update_status_handler(post_id, str(status).strip())
            return response, status_code

        except Exception as exc:
            logger.exception("Unexpected error in n8n status webhook")
            return jsonify({"error": "Internal server error", "message": str(exc)}), 500