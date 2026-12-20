from uuid import uuid4
from datetime import timedelta
from types import SimpleNamespace

import pytest

from orbit.providers import Google, HttpError, MAPPING, API, test_source as check_source, calendars
from orbit.sync import Notion, Connections
from orbit.store import Store, record, task
from orbit.planner import Planner
from orbit.commands import short


class NotionServer:
    def __init__(self):
        self.pages, self.calls = {}, []
        self.timeout = False
        self.source = str(uuid4())

    def __call__(self, method, path, json=None):
        self.calls.append((method, path, json))
        if path.endswith("/query"):
            chunk = list(self.pages.values())
            i = int(json.get("start_cursor", 0))
            return dict(results=chunk[i:i+1], next_cursor=str(i+1), has_more=i+1 < len(chunk))
        if path == "pages":
            uid = str(uuid4())
            self.pages[uid] = dict(id=uid, last_edited_time="v1", properties=json["properties"])
            if self.timeout:
                raise OSError("lost response")
            return self.pages[uid]
        page = self.pages[path.split("/")[-1]]
        if method == "PATCH":
            page.update(json, last_edited_time=str(uuid4()))
        return page


@pytest.fixture
def notion(bot):
    server = NotionServer()
    cfg = dict(source=server.source, mapping=MAPPING, status_type="select", marker=True)
    bot.db.settings(notion=cfg)
    return Notion(bot.db, server, cfg)


def test_notion_ack_loss_retry_and_undo(bot, notion):
    bot.ask("add book due Friday")
    notion.api.timeout = True
    with pytest.raises(OSError):
        notion.run()
    assert bot.db.pending()[0]["_uncertain"]
    notion.run()
    assert len(notion.api.pages) == 1 and not bot.db.pending()
    bot.ask("rename it to draft")
    notion.run()
    assert "pending" in bot.ask("undo")
    notion.run()
    page, = notion.api.pages.values()
    assert notion.read(page)["title"] == "book"
    bot.ask("delete it")
    bot.ask("yes")
    notion.run()
    assert page["in_trash"]
    bot.ask("undo")
    notion.run()
    assert not page["in_trash"]


def test_pagination_pull_and_conflict(bot, notion):
    bot.planner = Planner(bot.db)
    for name in ["essay", "lab"]:
        bot.ask("Add " + name)
    notion.run()
    page = next(iter(notion.api.pages.values()))
    page.update(last_edited_time="v2", properties=notion.properties(task("changed")))
    notion.run()
    assert "changed" in bot.ask("list")
    assert any(body and "start_cursor" in body for _, _, body in notion.api.calls)
    bot.ask("rename changed to local")
    page.update(last_edited_time="v3", properties=notion.properties(task("remote")))
    notion.run()
    preview = bot.ask("conflicts")
    assert "remote" in preview and "local" in preview
    assert "#" not in preview and "Inbox" not in preview and "_rev" not in preview
    item = bot.db.pending()[0]
    bot.ask("keep local " + short(item))
    bot.ask("no")
    assert bot.db.pending()[0]["_conflict"]
    assert "Use the remote version?" in bot.ask("use remote 1")
    bot.ask("yes")
    assert "remote" in bot.ask("list") and not bot.db.pending()


def test_uncertain_without_marker(bot, notion):
    notion.config["marker"] = False
    notion.api.timeout = True
    bot.ask("Add book")
    with pytest.raises(OSError):
        notion.run()
    notion.run()
    notion.run()
    assert bot.db.pending()[0]["_conflict"] and len(notion.api.pages) == 1


def test_access_is_read_only():
    props = {n: dict(type=t) for n, t in zip(MAPPING.values(), ["title", "date", "status", "select", "rich_text", "number"])}
    props["Status"]["status"] = dict(options=[dict(name=n) for n in ["Open", "Done"]])
    props["Priority"]["select"] = dict(options=[dict(name=n) for n in ["High", "Normal", "Low", "Urgent"]])
    def api(method, path, **kw):
        assert method == "GET" or path.endswith("/query")
        return dict(properties=props)
    assert check_source(api, str(uuid4()), MAPPING)["status_type"] == "status"
    del props["Due"]
    with pytest.raises(ValueError):
        check_source(api, str(uuid4()), MAPPING)


class GoogleServer:
    def __init__(self):
        self.events, self.calls, self.busy = {}, [], []

    def __call__(self, method, path, **kwargs):
        self.calls.append((method, path, kwargs))
        if path == "freeBusy":
            return dict(calendars=dict(work=dict(busy=self.busy)))
        uid = path.split("/")[-1]
        if method == "POST":
            body = kwargs["json"]
            assert "attendees" not in body and kwargs["params"]["sendUpdates"] == "none"
            uid = body["id"]
            self.events[uid] = dict(body, etag="1")
        if uid not in self.events:
            raise HttpError(404)
        if method in ("DELETE", "PATCH"):
            assert kwargs["headers"]["If-Match"] == self.events[uid]["etag"]
            if method == "DELETE":
                return self.events.pop(uid)
            self.events[uid].update(kwargs["json"], etag="2")
        return self.events[uid]


@pytest.fixture
def google(bot, now):
    g = Google(bot.db, GoogleServer(), dict(ids=[], target="work"))
    s = record("session", calendar="work", task="a", title="Draft", start=now.isoformat(), minutes=60)
    bot.db.change(s)
    return g, s


def test_booking_recheck_move_remove_and_idempotence(bot, google, now):
    g, s = google
    g.push(s)
    assert [c[1] for c in g.api.calls][-2] == "freeBusy"
    g.push(s)
    assert len(g.api.events) == 1
    s = bot.db.get(s["id"])
    g.push(dict(s, start=(now + timedelta(hours=2)).isoformat()))
    assert g.api.events[s["id"]]["etag"] == "2"
    g.push(dict(bot.db.get(s["id"]), deleted=True))
    assert not g.api.events


def test_busy_and_ownership(bot, google, now):
    g, s = google
    g.api.busy = [dict(start=now.isoformat(), end=(now+timedelta(hours=1)).isoformat())]
    g.push(s)
    assert not g.api.events and bot.db.pending()[0]["_conflict"]
    g.api.events[s["id"]] = {"id": s["id"], "etag": "other"}
    g.push(dict(s, deleted=True))
    assert g.api.events
    assert "Unrelated" in bot.db.pending()[0]["_conflict"]["reason"]


def test_backoff_and_demo(bot):
    responses = iter([SimpleNamespace(status_code=429, headers={"Retry-After": "0"}),
                      SimpleNamespace(status_code=200, json=lambda: {"ok": True})])
    assert API("https://example.invalid/", SimpleNamespace(request=lambda *a, **kw: next(responses)))("GET", "x")["ok"]
    db = Store(demo=True)
    db.settings(notion={"source": "none"}, google={"target": "none"})
    assert "Demo" in Connections(db, Planner(db)).run()


def test_calendar_access():
    def api(method, path, params):
        return dict(items=[dict(id="a", accessRole="reader"), dict(id="b", accessRole="writer")])
    assert calendars(api) == [("a", "a", False), ("b", "b", True)]
