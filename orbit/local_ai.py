"""Optional loopback-only phrasing help. No access to the task database or tools."""
import json
import os
import re
from pathlib import Path
import subprocess
import time
from dataclasses import dataclass
import requests

MODEL = "qwen2.5:1.5b"
HOST = "http://127.0.0.1:11434/api/"
READ = {"list": "list tasks", "next": "what should I do now", "week": "due this week",
        "brief": "briefing", "missed": "missed"}
ACTIONS = [*READ, "search", "complete", "reopen", "add", "unclear"]
SCHEMA = {"type": "object", "properties": {"action": {"type": "string", "enum": ACTIONS},
          "title": {"type": "string"}}, "required": ["action", "title"], "additionalProperties": False}

_server = None


def start_local():
    """Start only the installed Windows app's loopback service, on first use."""
    global _server
    if _server is not None and _server.poll() is None:
        return
    exe = Path(os.environ["LOCALAPPDATA"]) / "Programs" / "Ollama" / "ollama.exe"
    if not exe.is_file():
        raise ValueError("Open the Ollama app first.")
    env = dict(os.environ, OLLAMA_HOST="127.0.0.1:11434", OLLAMA_NO_CLOUD="1")
    _server = subprocess.Popen([str(exe), "serve"], cwd=exe.parent, env=env,
                               creationflags=subprocess.CREATE_NO_WINDOW, stdin=subprocess.DEVNULL,
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def local_request(endpoint, **body):
    with requests.Session() as session:
        session.trust_env = False
        def post(endpoint, body):
            r = session.post(HOST + endpoint, json=body, timeout=(1, 30), allow_redirects=False)
            if endpoint == "show" and r.status_code == 404:
                raise ValueError("Install qwen2.5:1.5b in Ollama.")
            if r.status_code != 200:
                raise ValueError("Local model unavailable.")
            return r.json()
        try:
            metadata = post("show", {"model": MODEL})
        except requests.ConnectionError:
            start_local()
            deadline = time.monotonic() + 8
            while True:
                time.sleep(.25)
                try:
                    metadata = post("show", {"model": MODEL})
                    break
                except requests.ConnectionError:
                    if time.monotonic() >= deadline:
                        raise
        if metadata.get("remote_model") or metadata.get("remote_host") or not metadata.get("model_info"):
            return None
        return post(endpoint, dict(model=MODEL, stream=False, keep_alive="45s",
                                   options=dict(temperature=0, num_ctx=1024, num_predict=90), **body))


def check_chat():
    """An explicit check using a fixed message. No profile data or chat history."""
    try:
        result = local_request("chat", messages=[{"role": "user", "content": "Reply with the word ready."}])
        if not result:
            return "Use the local qwen2.5:1.5b model. Remote models are blocked."
        if result["message"]["content"].strip():
            return "Ready · qwen2.5:1.5b answered locally."
    except (TypeError, KeyError, AttributeError):
        pass
    except ValueError as exc:
        if str(exc).startswith("Install qwen"):
            return "In PowerShell run ollama pull qwen2.5:1.5b"
    except OSError:
        return "Open Ollama and retry. Check port 11434."
    return "No usable reply. Check Ollama and qwen2.5:1.5b."


def propose(text):
    answer = local_request("generate", format=SCHEMA, prompt=text,
                           system="Classify one planner request. Copy an exact title from the user's text or leave it empty. "
                                  "Use unclear for time changes, multiple actions or anything unsupported.")
    return json.loads(answer["response"]) if answer else None


def conversation(history, text):
    """Text-only fallback. Never interpret an answer as a planner action."""
    system = ("You are Orbit, a friendly desktop companion. Answer in one or two short spoken sentences. "
              "You cannot see any calendar, task or account and cannot change anything. Never report "
              "actions, reminders, dates or bookings as performed. No markdown.")
    question = {"role": "user", "content": text}
    try:
        result = local_request("chat", messages=[{"role": "system", "content": system}, *history, question])
        answer = result["message"]["content"].strip()[:450]
        if not answer:
            raise ValueError()
    except (OSError, ValueError, TypeError, KeyError, AttributeError):
        return "I couldn’t start local chat. Open Ollama and check that qwen2.5:1.5b is installed."
    history.extend([question, {"role": "assistant", "content": answer}])
    del history[:-6]
    return "Chat · " + answer


@dataclass
class Request:
    """A snapshot with no database, planner or GUI access."""
    text: str
    history: list | None = None

    def generate(self):
        if self.history is None:
            return propose(self.text)
        return conversation(self.history, self.text)

    def finish(self, bot, result):
        # Only the planner thread may accept chat history or create a confirmation.
        if self.history is not None:
            bot.chat[:] = self.history
            return result
        return preview(bot, self.text, result) or "I’m not sure which task you mean. Try its name or say “list tasks”."


def preview(bot, text, data):
    if not isinstance(data, dict) or set(data) != {"action", "title"}:
        return None
    action, title = data["action"], data["title"]
    if not isinstance(action, str) or not isinstance(title, str):
        return None
    if action == "add" and title == text:
        # Small models sometimes copy the instruction as part of the title.
        # Never trim words inside a title or introduce words the user didn't say.
        title = re.sub(r"^(?:track|log) +", "", title, flags=re.I)
    if action in READ and not title:
        command = READ[action]
    elif (action in ("search", "complete", "reopen", "add") and 1 <= len(title) <= 100
          and title in text and title.lower() not in ("all", "all tasks", "all completed", "all open",
                                                       "it", "that", "this", "this task", "that task")
          and not title.startswith("#") and title == title.strip() and title.isprintable()):
        command = action + " " + title
    else:
        return None
    return bot.confirm("Local model suggests “" + command + "”. Run this command?",
                       lambda _: bot.route(command), [])
