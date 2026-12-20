"""Fixed HTTPS origins, desktop OAuth and Windows Credential Manager."""
import json
import time
from urllib.parse import quote
from datetime import datetime, timedelta
from uuid import UUID

import requests

NOTION = "https://api.notion.com/v1/"
GOOGLE = "https://www.googleapis.com/calendar/v3/"
SCOPES = ["https://www.googleapis.com/auth/" + s for s in
          ("calendar.events", "calendar.calendarlist.readonly", "calendar.freebusy")]
MAPPING = dict(title="Title", due="Due", status="Status", priority="Priority",
               project="Project", estimate="Estimate")


class Vault:
    @staticmethod
    def write(name, value):
        import win32cred
        win32cred.CredWrite(dict(Type=win32cred.CRED_TYPE_GENERIC, TargetName="Orbit.Desktop/" + name,
                                 UserName="Orbit", CredentialBlob=value.encode("utf-16-le"),
                                 Persist=win32cred.CRED_PERSIST_LOCAL_MACHINE), 0)

    @staticmethod
    def read(name):
        import win32cred
        try:
            cred = win32cred.CredRead("Orbit.Desktop/" + name, win32cred.CRED_TYPE_GENERIC, 0)
        except Exception:
            raise ValueError("Reconnect in Settings to restore credentials.") from None
        return cred["CredentialBlob"].decode("utf-16-le")

    @staticmethod
    def forget(name):
        import win32cred
        try:
            win32cred.CredDelete("Orbit.Desktop/" + name, win32cred.CRED_TYPE_GENERIC, 0)
        except Exception as exc:
            if getattr(exc, "winerror", None) != 1168:
                raise


class HttpError(OSError):
    def __init__(self, status):
        self.status = status
        super().__init__(f"Provider returned HTTP {status}. Check permissions and retry.")


class API:
    def __init__(self, root, session):
        self.root, self.session = root, session
        self.resume = 0

    def __call__(self, method, path, **kw):
        if self.resume > time.time():
            raise ValueError("Rate limit reached. Waiting before next sync.")
        for attempt in range(2):
            try:
                r = self.session.request(method, self.root + path, timeout=(5, 12),
                                         allow_redirects=False, **kw)
            except requests.RequestException:
                raise OSError("Provider unavailable. Local changes retained.") from None
            if r.status_code == 429:
                delay = r.headers.get("Retry-After", "10")
                delay = int(delay) if delay.isdigit() else 60
                self.resume = time.time() + delay
                if not attempt and delay <= 3:
                    time.sleep(delay)
                    continue
            if not 200 <= r.status_code < 300:
                raise HttpError(r.status_code)
            return {} if r.status_code == 204 else r.json()


def notion_api(token):
    session = requests.Session()
    session.headers.update({"Authorization": "Bearer " + token, "Notion-Version": "2026-12-01"})
    return API(NOTION, session)


def test_source(api, source, mapping):
    source = str(UUID(source))
    props = api("GET", "data_sources/" + source)["properties"]
    types = dict(title="title", due="date", status="select", priority="select",
                 project="rich_text", estimate="number")
    if len(set(mapping.values())) != 6:
        raise ValueError("Each field needs a distinct property.")
    for key, expected in types.items():
        field = props.get(mapping[key], {})
        if key == "status" and field.get("type") == "status":
            types[key] = expected = "status"
        if field.get("type") != expected:
            raise ValueError(f"Map {key} to an existing {expected} property.")
        if expected in ("status", "select"):
            names = {v["name"] for v in field[expected]["options"]}
            wanted = {"Open", "Done"} if key == "status" else {"Low", "Normal", "High", "Urgent"}
            if not wanted <= names:
                raise ValueError("Missing options in " + mapping[key] + " · " + ", ".join(sorted(wanted - names)))
    api("POST", f"data_sources/{source}/query", json={"page_size": 1})
    return dict(source=source, mapping=mapping, status_type=types["status"],
                marker=props.get("Orbit ID", {}).get("type") == "rich_text")


def authorize_google(client_id, secret):
    """Only a desktop client ID and secret are accepted. Never trust imported URLs."""
    from google_auth_oauthlib.flow import InstalledAppFlow
    config = dict(client_id=client_id, client_secret=secret,
                  auth_uri="https://accounts.google.com/o/oauth2/auth",
                  token_uri="https://oauth2.googleapis.com/token",
                  redirect_uris=["http://127.0.0.1"])
    flow = InstalledAppFlow.from_client_config({"installed": config}, SCOPES, autogenerate_code_verifier=True)
    credentials = flow.run_local_server(host="127.0.0.1", port=0, timeout_seconds=120,
                                        authorization_prompt_message=None, prompt="consent")
    if not credentials.refresh_token:
        raise ValueError("Google did not provide offline access. Reconnect.")
    return json.dumps([client_id, secret, credentials.refresh_token])


def google_api(config):
    from google.oauth2.credentials import Credentials
    from google.auth.transport.requests import AuthorizedSession
    cid, secret, refresh = json.loads(config)
    credentials = Credentials(None, refresh_token=refresh, client_id=cid, client_secret=secret,
                              token_uri="https://oauth2.googleapis.com/token", scopes=SCOPES)
    return API(GOOGLE, AuthorizedSession(credentials, refresh_timeout=12))


def pages(api, path, **params):
    while True:
        response = api("GET", path, params=dict(params))
        yield from response.get("items", [])
        if not response.get("nextPageToken"):
            break
        params["pageToken"] = response["nextPageToken"]


def calendars(api):
    return [(c["id"], c.get("summary", c["id"]), c["accessRole"] in ("owner", "writer"))
            for c in pages(api, "users/me/calendarList") if not c.get("deleted")]


def stamp(value):
    dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if not dt.tzinfo:
        raise ValueError("Provider omitted a timezone.")
    return dt


class Google:
    def __init__(self, db, api, config):
        self.db, self.api = db, api
        self.target = config["target"]
        self.ids = sorted(set(config["ids"] + [self.target]))
        if len(self.ids) > 50:
            raise ValueError("Choose up to 50 calendars.")

    def busy(self, start, end, ignore=None):
        data = self.api("POST", "freeBusy", json=dict(timeMin=start.isoformat(), timeMax=end.isoformat(),
                                                      items=[{"id": k} for k in self.ids]))
        result = []
        for key in self.ids:
            entry = data.get("calendars", {}).get(key)
            if not entry or entry.get("errors") or "busy" not in entry:
                raise ValueError("Availability is incomplete. Check selected calendars.")
            if ignore and key == self.target and entry["busy"]:
                # Free/busy cannot distinguish our old block from other overlapping events.
                for event in pages(self.api, self.path, timeMin=start.isoformat(), timeMax=end.isoformat(),
                                   singleEvents=True):
                    if (event["id"] != ignore and event.get("transparency") != "transparent"
                            and event.get("status") != "cancelled"):
                        # Keep usable gaps when searching a whole day. An
                        # all-day or incomplete entry still blocks the range.
                        a = event.get("start", {}).get("dateTime")
                        b = event.get("end", {}).get("dateTime")
                        result.append((stamp(a), stamp(b)) if a and b else (start, end))
            else:
                result.extend((stamp(b["start"]), stamp(b["end"])) for b in entry["busy"])
        return result

    @property
    def path(self):
        return "calendars/" + quote(self.target, safe="") + "/events"

    def conflict(self, row, message, remote=None):
        self.db.save(dict(row, _conflict=dict(reason=message, remote=remote)))

    def push(self, row):
        if row["calendar"] != self.target:
            return self.conflict(row, "Original calendar is no longer selected.")
        uid = row["id"]
        path = self.path + "/" + uid
        start = stamp(row["start"])
        end = start + timedelta(minutes=row["minutes"])
        existing = None
        try:
            existing = self.api("GET", path)
        except HttpError as exc:
            if exc.status not in (404, 410):
                raise
        if existing and existing.get("status") == "cancelled":
            existing = None
        if existing:
            owner = existing.get("extendedProperties", {}).get("private", {}).get("orbitSession")
            if (owner != uid or existing["id"] != uid or existing.get("attendees")
                    or existing.get("attendeesOmitted") or existing.get("recurrence")
                    or existing.get("recurringEventId")):
                return self.conflict(row, "Unrelated, recurring or shared event. No changes sent.")
            matches = (existing.get("start", {}).get("dateTime") and
                       stamp(existing["start"]["dateTime"]) == start and
                       stamp(existing["end"]["dateTime"]) == end)
            if existing["etag"] != row.get("_rev") and not (matches and not row["deleted"]):
                return self.conflict(row, "Google event changed.", existing)
        elif row.get("_remote") and not row["deleted"]:
            return self.conflict(row, "Google event was removed.")
        params = dict(sendUpdates="none")
        if row["deleted"]:
            if existing:
                self.api("DELETE", path, params=params, headers={"If-Match": existing["etag"]})
            self.db.save(dict(row, _dirty=False, _removed=True))
            return
        if existing and matches:
            ack = existing
        else:
            if self.busy(start, end, uid if existing else None):
                return self.conflict(row, "Time is now busy. Choose a different slot.")
            body = dict(start=dict(dateTime=start.isoformat()), end=dict(dateTime=end.isoformat()))
            if existing:
                ack = self.api("PATCH", path, json=body, params=params, headers={"If-Match": existing["etag"]})
            else:
                body.update(id=uid, summary=row["title"], extendedProperties={"private": {"orbitSession": uid}})
                ack = self.api("POST", self.path, json=body, params=params)
        if (ack.get("id") != uid or not ack.get("etag") or ack.get("status") == "cancelled"
                or stamp(ack["start"]["dateTime"]) != start or stamp(ack["end"]["dateTime"]) != end):
            raise ValueError("Event not acknowledged. Waiting to reconcile.")
        self.db.save(dict(row, _remote=uid, _rev=ack["etag"], _dirty=False))
