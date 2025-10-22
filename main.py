import os
from typing import Any, Dict, List

from flask import Flask, jsonify, render_template, request
from dotenv import load_dotenv
import requests

# Load environment variables from a .env file if present
load_dotenv()

app = Flask(__name__, static_folder="static", template_folder="templates")

# Configuration from environment
OPENROUTER_API_KEY = os.getenv("OPENROUTER_API_KEY")
OPENROUTER_BASE_URL = os.getenv("OPENROUTER_BASE_URL", "https://openrouter.ai/api/v1")
OPENROUTER_MODEL = os.getenv("OPENROUTER_MODEL", "meta-llama/llama-3.3-70b-instruct")
APP_NAME = os.getenv("APP_NAME", "My Chatbot")
APP_URL = os.getenv("APP_URL", "http://127.0.0.1:5000")
LANGUAGE = os.getenv("LANGUAGE", os.getenv("language", "English"))
OFFLINE_MODE = (os.getenv("OFFLINE_MODE", "false").lower() in {"1", "true", "yes", "on"})


def _validate_api_key() -> None:
    if OFFLINE_MODE:
        return
    if not OPENROUTER_API_KEY:
        raise RuntimeError(
            "OPENROUTER_API_KEY is not set. Create a .env file with OPENROUTER_API_KEY=<your_key> or set OFFLINE_MODE=true."
        )


def _generate_offline_reply(user_message: str, language: str) -> str:
    prefix = {
        "hi": "(Offline) Namaste! ",
        "en": "(Offline) Hi! ",
    }
    lang_key = "hi" if language.lower().startswith("hi") else "en"
    base = prefix[lang_key]
    if not user_message:
        return base + ("Main aapki madad ke liye yahan hoon." if lang_key == "hi" else "I'm here to help.")
    if any(w in user_message.lower() for w in ["hello", "hi", "hey", "namaste"]):
        return base + ("Aap kaise ho?" if lang_key == "hi" else "How can I help you today?")
    return base + ("Aapne kaha: " if lang_key == "hi" else "You said: ") + user_message


@app.after_request
def add_cors_headers(response):
    origin = request.headers.get("Origin") or "*"
    response.headers["Access-Control-Allow-Origin"] = origin
    response.headers["Vary"] = "Origin"
    response.headers["Access-Control-Allow-Headers"] = "Content-Type, Authorization"
    response.headers["Access-Control-Allow-Methods"] = "GET, POST, OPTIONS"
    return response


@app.get("/")
def index():
    title = APP_NAME
    return render_template("index.html", title=title, language=LANGUAGE)


@app.get("/api/health")
def health():
    return jsonify({"ok": True, "status": "healthy", "port": 5000})


@app.route("/api/chat", methods=["POST", "OPTIONS"], strict_slashes=False)
def api_chat():
    try:
        if request.method == "OPTIONS":
            return ("", 204)

        payload: Dict[str, Any] = request.get_json(force=True) or {}
        user_message: str = (payload.get("message") or "").strip()
        history: List[Dict[str, str]] = payload.get("history") or []
        system_prompt: str = payload.get("system") or f"You are a helpful AI assistant. Reply in {LANGUAGE}."
        temperature: float = float(payload.get("temperature") or 0.7)
        max_tokens: int = int(payload.get("max_tokens") or 512)

        if not user_message:
            return jsonify({"ok": False, "error": "Message is required."}), 400

        if OFFLINE_MODE:
            reply = _generate_offline_reply(user_message, LANGUAGE)
            return jsonify({"ok": True, "reply": reply})

        _validate_api_key()

        # Build messages in OpenAI-style format
        messages: List[Dict[str, str]] = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        for turn in history:
            role = turn.get("role") or "user"
            content = (turn.get("content") or "").strip()
            if content:
                messages.append({"role": role, "content": content})
        messages.append({"role": "user", "content": user_message})

        url = f"{OPENROUTER_BASE_URL}/chat/completions"
        headers = {
            "Authorization": f"Bearer {OPENROUTER_API_KEY}",
            "Content-Type": "application/json",
            "HTTP-Referer": APP_URL,
            "X-Title": APP_NAME,
        }
        data: Dict[str, Any] = {
            "model": OPENROUTER_MODEL,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
        }

        try:
            resp = requests.post(url, headers=headers, json=data, timeout=60)
            if resp.status_code >= 400:
                return jsonify({"ok": False, "error": f"Upstream error {resp.status_code}: {resp.text}"}), 502

            out = resp.json()
            content = (
                out.get("choices", [{}])[0]
                .get("message", {})
                .get("content", "")
                .strip()
            )
            if not content:
                return jsonify({"ok": False, "error": "Empty response from model."}), 502

            return jsonify({"ok": True, "reply": content})
        except requests.exceptions.RequestException:
            reply = _generate_offline_reply(user_message, LANGUAGE)
            return jsonify({"ok": True, "reply": reply, "mode": "offline"})

    except Exception as exc:  # Narrow handling for top-level safety
        return jsonify({"ok": False, "error": str(exc)}), 500


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.getenv("PORT", 5000)), debug=False)
