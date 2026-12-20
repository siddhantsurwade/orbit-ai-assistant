"""Short text for both the panel and offline spoken replies."""
import re
from dataclasses import dataclass

from .dates import CLOCK, DAY, clock, instant, label


@dataclass(frozen=True)
class CardAction:
    """A click references the displayed version, never a parsed task title."""
    operation: str
    snapshot: dict


class ListReply(str):
    def __new__(cls, rows, lines, *, routines=False):
        prefix = "My routines\n" if routines else ""
        reply = super().__new__(cls, prefix + "\n".join(lines))
        reply.routines = routines
        reply.rows, reply.lines = rows, lines
        first = ". ".join(text.replace("\n", ". ") for text in lines[:3])
        more = f". There are {len(rows)-3} more on screen." if len(rows) > 3 else ""
        reply.spoken = first + more
        return reply


# Only repair "due" homophones in a project followed by a complete time.
# Old task titles can still contain a stale dictated deadline after a move.
DICTATED_DUE = re.compile(
    r"^(.+?)\s+(?:to|in)\s+(?:project\s+)?([^,]+?),?\s+(?:you|do|dew)\s+"
    r"(" + DAY + r"\s+(?:at\s+)?(?:" + CLOCK + r"|\d{1,2}:\d{2}))$", re.I)


def title(row):
    if row.get("project") == "Inbox":
        old = DICTATED_DUE.fullmatch(row["title"])
        if old:
            return old[1]
    return row["title"]


def when(value, now):
    dt = instant(value, now.tzinfo)
    days = (dt.date() - now.date()).days
    if not 0 <= days < 7:
        return label(value, now.tzinfo)
    day = "today" if not days else dt.strftime("%A")
    return day + (" at " + clock(dt) if len(value) > 10 else "")


def describe(row, now, *, exact=False):
    """Keep meaningful details in a list. Leave internal fields in storage."""
    parts = [row["title"] if exact else title(row)]
    if row.get("project") and row["project"].casefold() != "inbox":
        parts.append(row["project"])
    if row.get("deleted"):
        parts.append("removed")
    if row["status"] == "Done":
        parts.append("completed")
    if row["priority"] != "Normal":
        parts.append(row["priority"].lower() + " priority")
    if row["estimate"]:
        parts.append(f"{row['estimate']} min")
    if row["due"]:
        parts.append("due " + when(row["due"], now))
    return ", ".join(parts)


def edited(row, op, now):
    name = title(row)
    if op == "priority":
        level = row["priority"].lower()
        if level == "urgent":
            return f"I’ve marked {name} as urgent."
        return f"I’ve marked “{name}” as {level} priority."
    if op == "estimate":
        return f"I’ve set the estimate for {name} to {row['estimate']} minutes."
    if op == "set project":
        if row["project"].casefold() == "inbox":
            return f"I’ve cleared the project for {name}."
        return f"I’ve moved {name} to {row['project']}."
    if op in ("rename", "edit"):
        return f"I’ve renamed it to {name}."
    if op == "clear deadline":
        return f"I’ve cleared the deadline for {name}."
    if op in ("move", "move deadline", "reschedule", "set deadline"):
        return f"{name} is now due {when(row['due'], now)}."
    if op == "reopen":
        return f"I’ve reopened {name}."
    return f"Done! I’ve checked off {name}."
