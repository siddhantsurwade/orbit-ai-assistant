"""Serial domain worker. All network and SQLite access stays off the GUI thread."""
from datetime import timedelta
import threading
from pathlib import Path
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from PySide6.QtCore import QObject, Signal, Slot

from .commands import Assistant
from .effort import budgets
from .local_ai import Request
from .replies import title, when
from .planner import Planner
from .providers import (Vault, authorize_google, calendars, google_api, notion_api,
                        test_source, HttpError, Google)
from .store import Store, task
from .sync import Connections

DEFAULTS = dict(timezone="Asia/Kolkata", mode="Pin anywhere", shortcut="Ctrl+Alt+O",
                morning="08:00", quiet_start="22:00", quiet_end="07:00", briefing=True,
                notifications=True, startup=False, cuda=False, spoken=False, ollama=False,
                voice_name="female", voice_style="Warm", handsfree=False, natural=True,
                chat=False, extra_wake=False, microphone="", follow_seconds=12, pause_frames=24)


class Worker(QObject):
    output = Signal(str, object)
    generated = Signal(object, object, bool)

    def __init__(self, folder, demo):
        super().__init__()
        self.folder, self.demo = Path(folder), demo
        self.db = self.bot = self.links = self.pending_google = self.pending_notion = None
        self.last_view = None
        self.last_timer = None
        self.latest = self.running = self.voice_turn = None
        self.generated.connect(self.model_finished)

    def cancel_model(self):
        if self.latest:
            self.latest = None
            self.output.emit("model_done", self.voice_turn)
            self.voice_turn = None

    def begin_model(self, request, current):
        """One running inference and at most one waiting request, always the newest."""
        self.latest, self.voice_turn = request, current
        self.output.emit("model_started", current)
        if not self.running:
            self.launch_model(request)

    def launch_model(self, request):
        self.running = request

        def run():
            try:
                result, ok = request.generate(), True
            except Exception:
                result, ok = "I couldn’t reach Ollama. I can still take direct requests.", False
            try:
                self.generated.emit(request, result, ok)
            except RuntimeError:
                pass  # Window closed while the model was answering.

        threading.Thread(target=run, daemon=True, name="Local conversation").start()

    @Slot(object, object, bool)
    def model_finished(self, request, result, ok):
        self.running = None
        if request is not self.latest:
            if self.latest:
                self.launch_model(self.latest)
            return
        current = self.voice_turn
        self.latest = self.voice_turn = None
        self.output.emit("model_done", current)
        if current is not None and current.stop.is_set():
            return
        reply = request.finish(self.bot, result) if ok else result
        self.bot.last_reply = reply
        if current is None:
            self.output.emit("reply", reply)
        else:
            self.output.emit("turn_reply", (current, reply))

    def options(self):
        return {k: self.db.pref(k, v) for k, v in DEFAULTS.items()} | {
            "notion": self.db.pref("notion"), "google": self.db.pref("google"),
            "position": self.db.pref("position"), "demo": self.demo}

    def start(self):
        self.folder.mkdir(parents=True, exist_ok=True)
        self.db = Store(self.folder / "orbit.sqlite3", self.demo)
        planner = Planner(self.db)
        self.bot = Assistant(self.db, planner=planner, defer_model=True)
        if self.demo and not self.db.pref("seeded"):
            now = self.bot.now
            self.db.save(task("Outline lunar habitat", "Design", now.replace(hour=17, minute=0).isoformat(), 45, "High"),
                         task("Review star charts", "Science", (now.date() + timedelta(days=2)).isoformat(), 60))
            self.db.settings(seeded=True)
        self.output.emit("settings", self.options())
        self.links = Connections(self.db, planner, load=False)
        self.overview()
        self.links.reload()
        self.links.run()
        self.tick()

    def overview(self):
        now = self.bot.now
        planner = self.bot.planner
        timer = self.db.pref("focus_timer")
        if timer != self.last_timer:
            self.last_timer = timer
            self.output.emit("timer_view", timer)
        rows = planner.active(now)
        sessions = sorted(((a, s) for a, b, s in planner.blocks(now) if b > now and a.date() == now.date()),
                          key=lambda pair: pair[0])
        if sessions:
            a, s = sessions[0]
            action = a.strftime("%I:%M %p").lstrip("0") + "  ·  " + s["title"]
        elif rows:
            high = {"Urgent": 4, "High": 3, "Normal": 2, "Low": 1}
            amounts = budgets(planner, now, rows)
            available = [r for r in rows if amounts[r["id"]].available and
                         not r.get("_conflict") and not r.get("_uncertain")]
            if available:
                item = min(available, key=lambda r: (not (r["due"] and r["due"][:10] <= now.date().isoformat()),
                                                      -high[r["priority"]], r["due"] or "9999"))
                action = f"{title(item)}  ·  {min(30, amounts[item['id']].available)} min"
            else:
                action = "Review open tasks"
        else:
            action = "All clear for today"
        deadlines = [title(r) + "  ·  " + when(r["due"], now)
                     for r in rows if r["due"]][:3]
        view = (action, deadlines, self.links.status())
        if view != self.last_view:
            self.last_view = view
            self.output.emit("overview", view)

    def tick(self):
        for message in self.bot.planner.tick(self.bot):
            self.output.emit("notice", message)

    def setup(self, job, value):
        db = self.db
        if self.demo:
            raise ValueError("Sync is disabled in the demo profile.")
        if job == "test_notion":
            token, source, mapping = value
            self.pending_notion = None
            config = test_source(notion_api(token), source, mapping)
            old = db.pref("notion_source")
            if old and config["source"] != old:
                raise ValueError("A different source was used with this profile. Reconnect the original source.")
            self.pending_notion = token, config
            self.output.emit("notion_ok", config)
        elif job == "enable_notion":
            if not self.pending_notion:
                raise ValueError("Test the connection first.")
            token, config = self.pending_notion
            Vault.write("Notion", token)
            with db.db:
                db.set("notion", config)
                db.set("notion_source", config["source"])
                for row in db.rows("task"):
                    if not row.get("_remote"):
                        db.mark(row)
            self.pending_notion = None
            self.links.reload()
            self.output.emit("settings", self.options())
            self.output.emit("reply", self.links.run())
        elif job == "authorize_google":
            self.pending_google = None
            secret = authorize_google(*value)
            available = calendars(google_api(secret))
            self.pending_google = (secret, available)
            self.output.emit("calendars", available)
        elif job == "enable_google":
            if not self.pending_google:
                raise ValueError("Sign in to Google first.")
            secret, available = self.pending_google
            target, ids = value
            if target not in [i for i, _, w in available if w] or not set(ids) <= {i for i, _, _ in available}:
                raise ValueError("Choose a writable calendar and calendars to check.")
            cfg = {"target": target, "ids": ids}
            google = Google(db, google_api(secret), cfg)
            google.busy(self.bot.now, self.bot.now + timedelta(hours=1))
            Vault.write("Google", secret)
            db.settings(google=cfg)
            self.pending_google = None
            self.links.reload()
            self.output.emit("settings", self.options())
            self.output.emit("reply", "Google Calendar connected. " + self.links.run())
        elif job == "disconnect":
            if value not in ("Notion", "Google"):
                return
            Vault.forget(value)
            db.settings(**{value.lower(): None}, sync_error="")
            self.links.reload()
            self.output.emit("settings", self.options())
            self.output.emit("reply", value + " disconnected. Local records retained.")

    @Slot(str, object)
    def run(self, job, value):
        try:
            if job == "start":
                self.start()
            elif not self.links:
                raise ValueError("Storage is unavailable. Check Local AppData access.")
            elif job in ("command", "turn"):
                current = None
                if job == "turn":
                    current, value = value
                    if current.stop.is_set():
                        return
                self.cancel_model()
                if current is not None:
                    try:
                        reply = self.bot.ask(value)
                    except Exception:
                        reply = "I couldn’t complete that. Check the plan before trying again."
                else:
                    reply = self.bot.ask(value)
                if isinstance(reply, Request):
                    self.begin_model(reply, current)
                    return
                if current is not None:
                    self.output.emit("turn_reply", (current, reply))
                else:
                    self.output.emit("reply", reply)
                if any(r.get("_dirty") and not r.get("_conflict") for r in self.db.pending()
                       if r["kind"] == "task" or (isinstance(value, str) and value.lower().startswith("undo"))):
                    self.links.run()
            elif job == "cancel_model":
                self.cancel_model()
                return
            elif job == "end_chat":
                self.cancel_model()
                self.bot.end_conversation()
                return
            elif job == "tick":
                self.tick()
            elif job in ("sync", "poll"):
                status = self.links.run()
                if job == "sync":
                    self.output.emit("reply", status)
            elif job == "options":
                if value.get("chat") is False or value.get("ollama") is False:
                    self.cancel_model()
                if value.get("chat") is False:
                    self.bot.chat.clear()
                try:
                    ZoneInfo(value.get("timezone", self.db.pref("timezone", DEFAULTS["timezone"])))
                except (ValueError, ZoneInfoNotFoundError):
                    raise ValueError("Use an IANA timezone, such as Asia/Kolkata.") from None
                self.db.settings(**{k: v for k, v in value.items() if k in DEFAULTS})
                self.output.emit("settings", self.options())
                self.output.emit("saved", None)
            elif job == "position":
                self.db.settings(position=value)
                return
            else:
                self.setup(job, value)
            self.overview()
        except Exception as exc:
            safe = (type(exc) in (ValueError, OSError, HttpError) and job != "authorize_google")
            message = str(exc) if safe else "Connection or storage error. Check access, settings and network."
            self.output.emit("error", message)
            if self.links:
                self.overview()
        finally:
            self.output.emit("finished", job)
