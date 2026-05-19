import logging
import re
from datetime import datetime, timedelta

from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.date import DateTrigger
from dotenv import load_dotenv

load_dotenv()

logger = logging.getLogger(__name__)

_scheduler: BackgroundScheduler | None = None

WEEKDAYS = {
    "monday": 0,
    "tuesday": 1,
    "wednesday": 2,
    "thursday": 3,
    "friday": 4,
    "saturday": 5,
    "sunday": 6,
}

SCHEDULE_KEYWORDS = (
    "schedule",
    "scheduled",
    "post at",
    "post on",
    "publish at",
    "publish on",
    "tomorrow",
    "next monday",
    "next tuesday",
    "next wednesday",
    "next thursday",
    "next friday",
    "next saturday",
    "next sunday",
)


def get_scheduler() -> BackgroundScheduler:
    global _scheduler
    if _scheduler is None:
        _scheduler = BackgroundScheduler()
        _scheduler.start()
        logger.info("APScheduler started")
    return _scheduler


def parse_schedule_instruction(instruction: str | None) -> datetime | None:
    """Parse natural-language schedule hints from an instruction string."""
    try:
        if not instruction or not instruction.strip():
            return None

        text = instruction.lower()
        if not any(keyword in text for keyword in SCHEDULE_KEYWORDS):
            return None

        now = datetime.now()
        target_date = now.date()
        hour = 9
        minute = 0

        if "tomorrow" in text:
            target_date = (now + timedelta(days=1)).date()

        next_day_match = re.search(
            r"next\s+(monday|tuesday|wednesday|thursday|friday|saturday|sunday)",
            text,
        )
        if next_day_match:
            weekday_name = next_day_match.group(1)
            target_weekday = WEEKDAYS[weekday_name]
            days_ahead = (target_weekday - now.weekday() + 7) % 7
            if days_ahead == 0:
                days_ahead = 7
            target_date = (now + timedelta(days=days_ahead)).date()
        else:
            day_match = re.search(
                r"\b(monday|tuesday|wednesday|thursday|friday|saturday|sunday)\b",
                text,
            )
            if day_match and "tomorrow" not in text:
                weekday_name = day_match.group(1)
                target_weekday = WEEKDAYS[weekday_name]
                days_ahead = (target_weekday - now.weekday()) % 7
                if days_ahead == 0:
                    days_ahead = 7
                target_date = (now + timedelta(days=days_ahead)).date()

        time_match = re.search(
            r"(\d{1,2})(?::(\d{2}))?\s*(am|pm)?",
            text,
        )
        if time_match:
            hour = int(time_match.group(1))
            minute = int(time_match.group(2) or 0)
            meridiem = time_match.group(3)
            if meridiem == "pm" and hour < 12:
                hour += 12
            if meridiem == "am" and hour == 12:
                hour = 0
            if meridiem is None and hour <= 7:
                hour += 12

        scheduled = datetime(
            year=target_date.year,
            month=target_date.month,
            day=target_date.day,
            hour=hour,
            minute=minute,
            second=0,
        )

        if scheduled <= now and "tomorrow" not in text:
            scheduled += timedelta(days=1)

        return scheduled
    except Exception as exc:
        logger.warning("Failed to parse schedule instruction: %s", exc)
        return None


def schedule_post(post_id: int, scheduled_time: datetime, callback_fn) -> str:
    """Schedule callback_fn to run at scheduled_time. Returns job id."""
    try:
        scheduler = get_scheduler()
        job = scheduler.add_job(
            callback_fn,
            trigger=DateTrigger(run_date=scheduled_time),
            args=[post_id],
            id=f"post_{post_id}_{int(scheduled_time.timestamp())}",
            replace_existing=True,
        )
        logger.info(
            "Scheduled post %s for %s (job %s)",
            post_id,
            scheduled_time.isoformat(),
            job.id,
        )
        return job.id
    except Exception as exc:
        logger.exception("Failed to schedule post %s", post_id)
        raise RuntimeError(f"Failed to schedule post: {exc}") from exc
