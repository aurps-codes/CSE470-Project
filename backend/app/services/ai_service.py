"""Calls the external AI API (Gemini or Groq) for the chatbot (F12).

Like email_service, this file talks to an outside service. It never raises:
when the AI is not set up or the call fails it returns None, and the chatbot
falls back to the FAQ list.
"""

import json
import urllib.request

from app import config

GEMINI_URL = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
GROQ_URL = "https://api.groq.com/openai/v1/chat/completions"


def _post_json(url, headers, body):
    headers = {"Content-Type": "application/json", "User-Agent": "TutorNest/1.0", **headers}
    request = urllib.request.Request(url, data=json.dumps(body).encode("utf-8"), headers=headers)
    with urllib.request.urlopen(request, timeout=config.AI_TIMEOUT_SECONDS) as response:
        return json.loads(response.read().decode("utf-8"))


def _ask_gemini(system_prompt, question):
    body = {
        "system_instruction": {"parts": [{"text": system_prompt}]},
        "contents": [{"role": "user", "parts": [{"text": question}]}],
    }
    url = GEMINI_URL.format(model=config.GEMINI_MODEL)
    data = _post_json(url, {"x-goog-api-key": config.GEMINI_API_KEY}, body)
    return data["candidates"][0]["content"]["parts"][0]["text"]


def _ask_groq(system_prompt, question):
    body = {
        "model": config.GROQ_MODEL,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": question},
        ],
    }
    data = _post_json(GROQ_URL, {"Authorization": "Bearer " + config.GROQ_API_KEY}, body)
    return data["choices"][0]["message"]["content"]


def ask_ai(system_prompt, question):
    """Return the AI's reply text, or None if the AI is not configured or fails."""
    try:
        if config.AI_PROVIDER == "groq" and config.GROQ_API_KEY:
            reply = _ask_groq(system_prompt, question)
        elif config.AI_PROVIDER == "gemini" and config.GEMINI_API_KEY:
            reply = _ask_gemini(system_prompt, question)
        else:
            return None
    except Exception as error:
        print("AI request failed:", error)
        return None

    reply = reply.strip() if isinstance(reply, str) else ""
    return reply or None
