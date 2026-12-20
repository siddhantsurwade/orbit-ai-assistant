"""Count reported work and future bookings in a single pass over the schedule."""
from dataclasses import dataclass
from datetime import timedelta

from .dates import instant

MINUTE = timedelta(minutes=1)


@dataclass
class Budget:
    estimate: int
    worked: int = 0
    reserved: int = 0

    @property
    def available(self):
        """Unestimated work gets one starter block until booked or reviewed."""
        if not self.estimate:
            return 0 if self.reserved or self.worked else 25
        return max(0, self.estimate - self.worked - self.reserved)


def budgets(planner, now, tasks):
    result = {t["id"]: Budget(t["estimate"]) for t in tasks}
    due = {t["id"]: instant(t["due"], now.tzinfo) for t in tasks if t["due"]}
    for start, end, session in planner.blocks(now):
        key = session["task"]
        if key not in result:
            continue
        if "worked" in session:
            result[key].worked += session["worked"]
        elif end > now and (key not in due or end <= due[key]):
            result[key].reserved += int((end - max(start, now)) / MINUTE)
    return result
