"""Notion outbox reconciliation and explicit conflict previews."""
from datetime import datetime
from uuid import UUID

from .commands import short
from .dates import zone, label
from .replies import describe
from .providers import HttpError, notion_api, google_api, Google, Vault, stamp
from .store import task


def rich(value):
    return [{"type": "text", "text": {"content": value}}]


def plain(parts):
    return "".join(p.get("plain_text", p.get("text", {}).get("content", "")) for p in parts)


class Notion:
    def __init__(self, db, api, config):
        self.db, self.api, self.config = db, api, config
        self.path = "data_sources/" + str(UUID(config["source"])) + "/query"
        self.fields, self.status = config["mapping"], config["status_type"]

    def properties(self, r):
        fields = dict(title={"title": rich(r["title"])},
                      due={"date": {"start": r["due"]} if r["due"] else None},
                      status={self.status: {"name": r["status"]}},
                      priority={"select": {"name": r["priority"]}},
                      project={"rich_text": rich(r["project"])}, estimate={"number": r["estimate"]})
        props = {self.fields[k]: v for k, v in fields.items()}
        if self.config["marker"]:
            props["Orbit ID"] = {"rich_text": rich(r["id"])}
        return props

    def read(self, page):
        p = {k: page["properties"][v] for k, v in self.fields.items()}
        status = (p["status"][self.status] or {}).get("name", "Open")
        priority = (p["priority"]["select"] or {}).get("name", "Normal")
        due = p["due"]["date"]
        if due and due.get("end"):
            raise ValueError("Due must be a single date or time, not a range.")
        if status not in ("Open", "Done") or priority not in ("Low", "Normal", "High", "Urgent"):
            raise ValueError("Unsupported Status or Priority. Check your Notion options.")
        estimate = p["estimate"]["number"] or 0
        if estimate < 0 or int(estimate) != estimate:
            raise ValueError("Estimate must be whole minutes.")
        return dict(title=plain(p["title"]["title"]) or "Untitled",
                    project=plain(p["project"]["rich_text"]) or "Inbox", status=status,
                    priority=priority, due=due and due["start"], estimate=int(estimate),
                    deleted=bool(page.get("in_trash")))

    def query(self):
        body = {"page_size": 100}
        while True:
            response = self.api("POST", self.path, json=dict(body))
            yield from (r for r in response["results"] if r.get("object", "page") == "page")
            if not response.get("has_more"):
                break
            cursor = response.get("next_cursor")
            if not cursor or cursor == body.get("start_cursor"):
                raise ValueError("Notion pagination incomplete.")
            body["start_cursor"] = cursor

    def accept(self, row, page, data):
        remote = dict(row, **data, _remote=page["id"], _rev=page["last_edited_time"],
                      _dirty=False, _conflict=None, _uncertain=False)
        self.db.save(*self.db.obsolete(remote), remote)

    def merge(self, row, page):
        data = self.read(page)
        if not row:
            self.accept(task(data["title"]), page, data)
        elif row.get("_rev") != page["last_edited_time"] or row.get("_conflict"):
            if row.get("_dirty") and any(row[k] != v for k, v in data.items()):
                self.db.save(dict(row, _conflict=dict(reason="Notion also changed.", remote=data,
                                                       rev=page["last_edited_time"], page=page["id"])))
            else:
                self.accept(row, page, data)

    def run(self):
        # Fetch a complete view before considering a retry. Absence alone is not deletion.
        pages = {p["id"]: p for p in self.query()}
        rows = self.db.rows("task", True)
        linked = {r["_remote"]: r for r in rows if r.get("_remote")}
        fresh = set(pages) - set(linked)
        for row in rows:
            if not row.get("_uncertain"):
                continue
            matches = []
            for key in fresh:
                p = pages[key]
                marker = plain(p["properties"].get("Orbit ID", {}).get("rich_text", []))
                if marker == row["id"] or (not self.config["marker"] and
                                            self.read(p) == row["_uncertain"]):
                    matches.append(p)
            if len(matches) == 1 and self.config["marker"]:
                page = matches[0]
                fresh.remove(page["id"])
                linked[page["id"]] = row
                self.merge(row, page)
            else:
                for p in matches:
                    fresh.discard(p["id"])
                candidate = matches[0] if len(matches) == 1 else None
                self.db.save(dict(row, _conflict=dict(
                    reason="Uncertain create. Check Notion before linking or retrying.",
                    remote=self.read(candidate) if candidate else None,
                    rev=candidate and candidate["last_edited_time"], page=candidate and candidate["id"],
                    count=len(matches))))
        for uid, row in linked.items():
            if uid not in pages and row["deleted"] and not row.get("_dirty"):
                continue
            page = pages.get(uid) or self.api("GET", "pages/" + str(UUID(uid)))
            parent = page.get("parent", {}).get("data_source_id")
            if parent and UUID(parent) != UUID(self.config["source"]):
                self.db.save(dict(row, _conflict={"reason": "Page moved outside this data source."}))
                continue
            self.merge(self.db.get(row["id"]), page)
        for uid in sorted(fresh):
            self.merge(None, pages[uid])
        for row in self.db.rows("task", True):
            if row.get("_dirty") and not row.get("_conflict") and not row.get("_uncertain"):
                self.push(row)

    def push(self, row):
        if row.get("_remote"):
            path = "pages/" + str(UUID(row["_remote"]))
            current = self.api("GET", path)
            if current["last_edited_time"] != row["_rev"]:
                self.merge(row, current)
                return
            body = {"in_trash": row["deleted"]}
            if not row["deleted"]:
                body["properties"] = self.properties(row)
            page = self.api("PATCH", path, json=body)
        elif row["deleted"]:
            self.db.save(dict(row, _dirty=False))
            return
        else:
            body = dict(parent=dict(type="data_source_id", data_source_id=self.config["source"]),
                        properties=self.properties(row))
            snapshot = {k: row[k] for k in [*self.fields, "deleted"]}
            self.db.save(dict(row, _uncertain=snapshot))
            try:
                page = self.api("POST", "pages", json=body)
            except HttpError as exc:
                if exc.status in (400, 401, 403, 404, 429):
                    self.db.save(dict(row, _uncertain=False))
                raise
        self.db.save(dict(row, _remote=page["id"], _rev=page["last_edited_time"],
                          _dirty=False, _uncertain=False, _conflict=None))


def review(bot, low):
    items = [r for r in bot.db.pending() if r.get("_conflict")]

    def details(r):
        c = r["_conflict"]
        other = c.get("remote")
        remote_text = "No matching entry"
        if r["kind"] == "task":
            local_text = describe(r, bot.now, exact=True)
            if other:
                remote_text = describe(other, bot.now, exact=True)
        else:
            local_text = f"{r['title']}, {label(r['start'], bot.now.tzinfo)}, {r['minutes']} min"
            if r["deleted"]:
                local_text += ", removal requested"
            if other:
                start = other["start"]
                end = other["end"]
                remote_text = (other.get("summary", "Work session") + ", " +
                               label(start.get("dateTime") or start["date"], bot.now.tzinfo) +
                               " to " + label(end.get("dateTime") or end["date"], bot.now.tzinfo))
        return f"{c['reason']}\nLocal · {local_text}\nRemote · {remote_text}"

    if low == "conflicts":
        return ("\n".join(f"{i}. {details(item)}" for i, item in enumerate(items, 1))
                + "\nSay use remote 1 or keep local 1 to review the first change."
                if items else "No conflicts.")
    found = [r for i, r in enumerate(items, 1) if low.split()[-1] in (short(r), str(i))]
    if len(found) != 1:
        return "Say conflicts and choose a change by number."
    r, = found
    c = r["_conflict"]
    remote = c.get("remote")
    local = low.startswith("keep local")
    change = dict(r, _conflict=None, _dirty=local, _uncertain=False)
    if r["kind"] == "task":
        if remote:
            change.update(_remote=c["page"], _rev=c["rev"])
            if not local:
                change.update(remote)
        elif not (r.get("_uncertain") and local and c.get("count") == 0):
            return "Verify the page and Orbit ID in Notion, then refresh. No safe match."
    elif remote:
        if not remote.get("start", {}).get("dateTime"):
            return "Review this all-day event in Google first."
        change.update(_rev=remote["etag"], _remote=r["id"])
        if not local:
            start, end = stamp(remote["start"]["dateTime"]), stamp(remote["end"]["dateTime"])
            change.update(start=start.isoformat(), minutes=int((end - start).total_seconds() / 60), deleted=False)
    elif not local and not r.get("_remote"):
        change.update(deleted=True)
    elif not local:
        return "Review the original event in Google before changing it."
    elif "busy" not in c["reason"]:
        return "Cannot overwrite this event. Check the original calendar."

    def apply(_):
        bot.db.save(*bot.db.obsolete(change), change)
        return "Resolution saved." + (" Sync pending." if local else "")

    question = "Keep your local change?" if local else "Use the remote version?"
    return bot.confirm(details(r) + "\n" + question, apply, [r])


class Connections:
    """Construct only opted-in connectors. No HTTP requests in a local or demo profile."""
    def __init__(self, db, planner, load=True):
        self.db, self.planner = db, planner
        self.notion = None
        if load:
            self.reload()

    def reload(self):
        self.planner.calendar = self.notion = self.planner.cache = None
        if self.db.enabled("task"):
            self.notion = Notion(self.db, notion_api(Vault.read("Notion")), self.db.pref("notion"))
        if self.db.enabled("session"):
            self.planner.calendar = Google(self.db, google_api(Vault.read("Google")), self.db.pref("google"))

    def run(self):
        errors = []
        for name, connector in [("Notion", self.notion), ("Google", self.planner.calendar)]:
            if connector:
                try:
                    if name == "Notion":
                        connector.run()
                    else:
                        for row in self.db.rows("session", True):
                            if row.get("_dirty") and not row.get("_conflict"):
                                if not row["deleted"] and stamp(row["start"]) <= datetime.now(zone(self.db)):
                                    connector.conflict(row, "The proposed start has passed.")
                                else:
                                    connector.push(row)
                        self.planner.cache = None
                except Exception as exc:
                    detail = str(exc) if isinstance(exc, HttpError) or type(exc) in (OSError, ValueError) else "Check access and field mapping."
                    errors.append(name + " · " + detail)
        if not errors and (self.notion or self.planner.calendar) and not self.db.pending():
            self.db.settings(last_sync=datetime.now(zone(self.db)).strftime("%d %b %H:%M"))
        self.db.settings(sync_error="\n".join(errors))
        return self.status()

    def status(self):
        pending = self.db.pending()
        count = sum(bool(r.get("_conflict")) for r in pending)
        enabled = [s for s, v in (("Notion", self.notion), ("Google", self.planner.calendar)) if v]
        base = " + ".join(enabled) or ("Demo · offline" if self.db.demo else "Local only")
        if enabled:
            base += " · Last sync " + self.db.pref("last_sync", "—")
        if pending:
            base += f" · {len(pending)} pending"
        if count:
            base += f" · {count} conflict(s)"
        return base + (" · " + self.db.pref("sync_error") if self.db.pref("sync_error") else "")
