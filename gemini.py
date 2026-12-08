"""Optional Cloud mode: ask Google's Gemini instead of the local model.

Needs a free API key from Google AI Studio, either in config.json ("gemini_api_key")
or in a file called .env (GEMINI_API_KEY=your-key-here). Both files stay off GitHub.
The screen picture and question are sent to Google when this mode is used.
"""
import json
import os
from pathlib import Path

import requests

from ask import SYSTEM_PROMPT, AskError

BASE = "https://generativelanguage.googleapis.com/v1beta/models"
# Tried in order; the first one your key can use is remembered
MODELS = ["gemini-3.5-flash", "gemini-3.1-flash-lite", "gemini-2.5-flash"]
# Newer Gemini models "think" before answering, which can take tens of seconds.
# Low thinking keeps answers quick; 2.5 models use a budget instead (0 = off).
THINKING = {"gemini-2.5-flash": {"thinkingBudget": 0}}
DEFAULT_THINKING = {"thinkingLevel": "low"}
ENV_FILE = Path(__file__).with_name(".env")
CONFIG_FILE = Path(__file__).with_name("config.json")
_working_model = None


def api_key():
    """Reads the key from config.json, the environment, or the .env file next to this script."""
    if CONFIG_FILE.exists():
        try:
            key = json.loads(CONFIG_FILE.read_text(encoding="utf-8")).get("gemini_api_key", "")
            if key.strip():
                return key.strip()
        except ValueError:
            pass
    if os.environ.get("GEMINI_API_KEY"):
        return os.environ["GEMINI_API_KEY"].strip()
    if ENV_FILE.exists():
        for line in ENV_FILE.read_text(encoding="utf-8").splitlines():
            name, _, value = line.partition("=")
            if name.strip() == "GEMINI_API_KEY" and value.strip():
                return value.strip().strip('"').strip("'")
    return ""


def model_name():
    return _working_model or MODELS[0]


def _body(image_b64, question, history):
    contents = []
    for earlier_question, earlier_answer in list(history)[-4:]:
        contents.append({"role": "user", "parts": [{"text": earlier_question}]})
        contents.append({"role": "model", "parts": [{"text": earlier_answer}]})
    parts = [{"text": question}]
    if image_b64:
        parts.insert(0, {"inline_data": {"mime_type": "image/jpeg", "data": image_b64}})
    else:
        parts[0]["text"] += "\n\n(The screen is not shared right now, so there is no picture.)"
    contents.append({"role": "user", "parts": parts})
    return {"system_instruction": {"parts": [{"text": SYSTEM_PROMPT}]},
            "contents": contents,
            "generationConfig": {"temperature": 0.3}}


def _with_thinking(body, model):
    config = dict(body["generationConfig"], thinkingConfig=THINKING.get(model, DEFAULT_THINKING))
    return dict(body, generationConfig=config)


def _post(model, body, key):
    return requests.post(f"{BASE}/{model}:streamGenerateContent", params={"alt": "sse"},
                         headers={"x-goog-api-key": key}, json=body, stream=True, timeout=(10, 120))


def ask(image_b64, question, history=()):
    """Yields the answer in small pieces as Gemini writes it."""
    global _working_model
    key = api_key()
    if not key:
        raise AskError("Cloud mode needs a free Gemini API key. Get one at aistudio.google.com, paste it "
                       "between the quotes after \"gemini_api_key\" in config.json, and restart Prism AI.")
    body = _body(image_b64, question, history)
    candidates = [_working_model] if _working_model else MODELS
    for model in candidates:
        try:
            reply = _post(model, _with_thinking(body, model), key)
            if reply.status_code == 400 and "thinking" in reply.text.lower():
                reply.close()
                reply = _post(model, body, key)  # this model does not accept the thinking setting
        except requests.RequestException:
            raise AskError("Could not reach Gemini. Check your internet connection.")
        with reply:
            if reply.status_code == 404:
                continue  # this model is not available to your key; try the next one
            if reply.status_code in (400, 401, 403):
                raise AskError(f"Gemini refused the request ({reply.status_code}). Check the API key in .env. "
                               f"Details: {reply.text[:160]}")
            if reply.status_code == 429:
                raise AskError("You have reached Gemini's free limit for now. Wait a minute (or until "
                               "tomorrow for the daily limit), or switch to Fast or Accurate.")
            if reply.status_code != 200:
                raise AskError(f"Gemini answered with an error ({reply.status_code}): {reply.text[:160]}")
            _working_model = model
            for line in reply.iter_lines(decode_unicode=True):
                if not line or not line.startswith("data:"):
                    continue
                chunk = json.loads(line[5:].strip())
                for candidate in chunk.get("candidates", []):
                    for part in candidate.get("content", {}).get("parts", []):
                        if part.get("text"):
                            yield part["text"]
            return
    raise AskError("None of the Gemini models in gemini.py are available to your key. "
                   "Check the current model names at ai.google.dev/gemini-api/docs/models.")
