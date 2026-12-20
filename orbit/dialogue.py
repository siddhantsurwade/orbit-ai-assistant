"""Conversational forms shared by the keyboard, dictation and live sessions."""
import re

from .dates import CLOCK, DAY, WORDS, clock, label, normalize_duration

ADDRESS = re.compile(r"^(?:hey|hay|hi|okay|ok|hello)[, .!-]+(?:orbit|or bit|orbid|orb it|"
                     r"our bit|are bit|or bet|or bed|or b it)\b[, .!?:-]*", re.I)
HEARD_ADDRESS = re.compile(r"^(?:you (?:are|or) bit|you're bit|you orbit|a or bit|a orbit|"
                           r"hey[, .!-]+your bit)\b[, .!?:-]*", re.I)
WHEN = (r"(?:(?:on )?(?:next )?" + DAY + r"(?:,? (?:at |by )?)?|(?:at |by )?)"
        r"(?:" + CLOCK + r"|\d{1,2}:\d{2})|(?:on )?(?:next )?" + DAY)
DEADLINE = re.compile(
    r"(?:(?:i (?:need|have|want) to|i've got to|i must|remember to) (?P<todo>.+?) (?:by|before)|"
    r"(?:i have |i've got )?(?:my|the|a|an) (?P<name>.+?) (?:is |that's )?due|"
    r"(?:i have|i've got) (?P<assignment>.+?) due) (?P<deadline>" + WHEN + r")", re.I)
REVISE = re.compile(r"(?:(?:make it|move it to|change it to|it's due|it is due|due) )?(" + WHEN + r")", re.I)


def implied_task(text):
    """Only infer a task from an explicit deadline. The caller must preview it."""
    m = DEADLINE.fullmatch(text)
    if m:
        title = m["todo"] or m["name"] or m["assignment"]
        return title.strip(" ,."), m["deadline"]


def strip_address(text, activated=False):
    """Recover misheard names only at the beginning of an addressed turn."""
    rest = ADDRESS.sub("", text)
    if rest != text:
        return rest
    rest = HEARD_ADDRESS.sub("", text)
    if activated or re.match(r"^(?:on )?" + DAY + r"[, ]+(?:i have|i've got|i'm busy)\b", rest, re.I):
        return rest
    return text


def phrase(text, bot):
    text = strip_address(text) or "hello"
    text = re.sub(r"^(?:(?:could|would|can|will) you (?:please )?|please )",
                  "", text, flags=re.I)
    text = re.sub(r"[, ]+please$", "", text, flags=re.I)
    text = normalize_duration(text)
    text = re.sub(r"\b(at|to|until|till|after|before|from|between|and) noon\b", r"\1 12 PM", text, flags=re.I)
    if (bot.awaiting_time or bot.event_draft or bot.reminder_draft or bot.inferred
            or bot.routine_draft or bot.series_draft) and text.lower() == "noon":
        return "12 PM"
    low = text.lower()
    if bot.choice:
        choice = re.fullmatch(r"(?:the |number |option )?([a-z]+)(?: one)?", low)
        if choice:
            numbers = {**WORDS, "first": 1, "second": 2, "third": 3, "fourth": 4, "fifth": 5}
            if choice[1] in numbers:
                return str(numbers[choice[1]])
    if bot.pending:
        if low in ("yes go ahead", "yes, go ahead", "yes do it", "go ahead", "yep", "yeah",
                   "yes, do it", "sounds good", "book it", "that's right", "yes, that's right"):
            return "yes"
        if low in ("no thanks", "no thank you", "no, thank you", "don't do that", "nope", "never mind"):
            return "no"
    if low in ("what do i have to do", "what are my tasks", "read my tasks", "show me my tasks"):
        return "list tasks"
    if low in ("what should i do", "what do i do next", "what should i do next", "what's up next"):
        return "next"
    if low in ("what did i miss today", "did i miss anything"):
        return "missed"
    if bot.work_draft and low in ("mark it as done", "i'm done with it", "i finished it", "i'm done with that"):
        return "i did it"
    if low in ("mark it as done", "i'm done with it", "i finished it", "i'm done with that"):
        return "complete it"
    if bot.last_availability:
        from .agenda import follow_up
        revised = follow_up(bot, low)
        if revised:
            return revised
    day = re.fullmatch(r"(?:what(?:'s| is) (?:on |planned for |my day like )|what do i have |how about |what about |"
                       r"what does my day look like |show me my schedule (?:for )?)(" + DAY + ")", low)
    if day and not bot.event_draft:
        return "show my schedule " + day[1]
    # Interruptions can revise an unconfirmed proposal. Do not apply a yes/no
    # prefix if the speaker is also giving a correction.
    edited = re.sub(r"^(?:(?:no|wait|sorry|actually|instead|i meant|i mean)[, .]+)+", "", text, flags=re.I)
    if edited != text and re.search(CLOCK + "|" + DAY + r"|\d{1,2}:\d{2}|\b(?:hours?|minutes?)\b", edited, re.I):
        text = edited
    if bot.event_draft or bot.series_draft:
        text = re.sub(r"^(?:(?:move|change|shift) (?:it|that) to|what about|how about) ",
                      "make it ", text, flags=re.I)
    elif (bot.session or bot.focus) and not (bot.routine_draft or bot.work_draft or bot.alternatives):
        m = re.fullmatch(r"(?:make it |change it to |push it to |shift it to )(.+)", text, re.I)
        if m and re.search(CLOCK + "|" + DAY + r"|\d{1,2}:\d{2}", m[1], re.I):
            return "move it to " + m[1]
    return text


def quick_reply(bot, text):
    """These interjections leave an unfinished proposal intact."""
    low = text.lower()
    if low in ("say that again", "repeat", "repeat that", "what did you say", "say it again", "come again"):
        return bot.last_reply or "What would you like to plan?"
    if low in ("hi", "hey", "hello", "hey orbit", "hi orbit", "hello orbit", "good morning", "good evening"):
        return "Hi! What’s on your mind?"
    if low in ("how are you", "how are you doing"):
        return "I’m here and ready. How’s your day going?"
    if low in ("hear me", "listen to me", "are you there", "are you listening", "are you awake"):
        return "I’m here. What’s on your mind?"
    if low in ("thank you", "thanks", "thanks orbit", "thank you orbit"):
        return "You’re welcome."
    if low in ("what time is it", "what's the time", "what is the time"):
        return "It’s " + clock(bot.now) + "."
    if low in ("what day is it", "what's today's date", "what is today's date"):
        return bot.now.strftime("Today is %A, %d %B.")
    if low in ("when is it", "when is it due", "what time is that", "what time does it start",
               "how long is it", "what's the deadline"):
        if bot.event_draft:
            return bot.last_reply
        if bot.session and "due" not in low and "deadline" not in low:
            s = bot.db.get(bot.session)
            if s and not s["deleted"]:
                return f"{s['title']} starts {label(s['start'], bot.now.tzinfo)} and lasts {s['minutes']} minutes."
        if bot.focus:
            row = bot.db.get(bot.focus)
            if row and not row["deleted"]:
                return bot.describe(row)
        return "Which plan do you mean?"
    if low in ("what can you do", "what can i ask you"):
        return "I can plan your day, protect a time slot or remind you. Try “What’s next?”"
    return None
