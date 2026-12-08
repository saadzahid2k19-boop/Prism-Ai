"""Step 2: send a picture and a question to a vision model running in Ollama."""
import json

import requests

OLLAMA_URL = "http://localhost:11434"
DEFAULT_MODEL = "qwen2.5vl:7b"
MODELS = {"Fast": "qwen2.5vl:3b", "Accurate": "qwen2.5vl:7b"}
CONTEXT = 4096  # small enough that the 7b model stays fully on an 8 GB graphics card

SYSTEM_PROMPT = (
    "You are Prism AI, a screen assistant that sits beside the user while they work. "
    "The picture is what is on their screen right now. Answer their question using what you can see. "
    "If they ask about a word, term or idea on the screen, explain it in plain language with a short example. "
    "If the answer is not visible on the screen, say so instead of guessing. Keep answers short and clear. "
    "For coding questions: read the task on the screen carefully, then give complete, runnable code in one "
    "fenced code block with the language name (for example ```python), keeping the indentation exact. "
    "Check that the code would run and gives the right result before answering, then explain it in a few lines."
)


class AskError(Exception):
    """Something the user can fix, with a message that says how."""


def check_ollama(model):
    try:
        reply = requests.get(f"{OLLAMA_URL}/api/tags", timeout=3)
        reply.raise_for_status()
    except requests.RequestException:
        raise AskError("Ollama is not running. Start the Ollama app (look for its icon in the system tray) and try again.")
    names = [m["name"] for m in reply.json().get("models", [])]
    if model not in names and f"{model}:latest" not in names:
        raise AskError(f"The model {model} is not downloaded yet. Run:  ollama pull {model}")


KEEP_LOADED = -1  # keep the model in the graphics card until the app closes


def warm_up(model=DEFAULT_MODEL):
    """Loads the model into the graphics card now, so the first question is quick."""
    check_ollama(model)
    try:
        requests.post(f"{OLLAMA_URL}/api/generate",
                      json={"model": model, "keep_alive": KEEP_LOADED, "options": {"num_ctx": CONTEXT}}, timeout=300).raise_for_status()
    except requests.RequestException as problem:
        raise AskError(f"Could not load {model}: {problem}")


def unload(model=DEFAULT_MODEL):
    """Frees the graphics card when the app closes."""
    try:
        requests.post(f"{OLLAMA_URL}/api/generate", json={"model": model, "keep_alive": 0}, timeout=2)
    except requests.RequestException:
        pass


def ask(image_b64, question, model=DEFAULT_MODEL, history=(), check=True):
    """Yields the answer in small pieces as the model writes it.

    image_b64 can be None when screen sharing is off. history is a list of
    (question, answer) pairs from earlier in the chat, so follow-up questions make sense.
    """
    if check:
        check_ollama(model)
    messages = [{"role": "system", "content": SYSTEM_PROMPT}]
    for earlier_question, earlier_answer in list(history)[-4:]:
        messages += [{"role": "user", "content": earlier_question},
                     {"role": "assistant", "content": earlier_answer}]
    latest = {"role": "user", "content": question}
    if image_b64:
        latest["images"] = [image_b64]
    else:
        latest["content"] = question + "\n\n(The screen is not shared right now, so there is no picture.)"
    messages.append(latest)
    body = {
        "model": model,
        "stream": True,
        "keep_alive": KEEP_LOADED,
        "options": {"num_ctx": CONTEXT},
        "messages": messages,
    }
    try:
        with requests.post(f"{OLLAMA_URL}/api/chat", json=body, stream=True, timeout=(5, 300)) as reply:
            if reply.status_code != 200:
                raise AskError(f"Ollama answered with an error ({reply.status_code}): {reply.text[:200]}")
            for line in reply.iter_lines():
                if not line:
                    continue
                part = json.loads(line)
                if part.get("error"):
                    raise AskError(part["error"])
                yield part.get("message", {}).get("content", "")
                if part.get("done"):
                    return
    except requests.Timeout:
        raise AskError("The model took too long to answer. Try again, or try a smaller picture (--width 1280).")
    except requests.RequestException:
        raise AskError("Lost contact with Ollama. Check that the Ollama app is running, then ask again.")
