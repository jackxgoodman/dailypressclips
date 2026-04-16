"""
APScheduler-based daily job runner for Daily Press Clips.

Start with:  python main.py run
The process blocks and sends the digest at the configured time every day.
"""

import logging
import signal
import sys
from datetime import datetime

import pytz
from apscheduler.schedulers.blocking import BlockingScheduler
from apscheduler.triggers.cron import CronTrigger

import composer
import config as cfg_module
import fetcher
import sender

logger = logging.getLogger(__name__)


def _run_job() -> None:
    """Fetch articles, compose, and send the daily digest."""
    stamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    print(f"[{stamp}] Starting daily press clips job…")

    try:
        cfg = cfg_module.load_config()
        articles = fetcher.fetch_all_articles(cfg)

        total = sum(len(v) for v in articles.values())
        if total == 0:
            print(f"[{stamp}] Warning: no articles found — email not sent.")
            return

        subject, html_body, text_body = composer.compose_email(articles, cfg)
        sender.send_email(cfg, subject, html_body, text_body)
        print(f"[{stamp}] Email sent ({total} articles).")
    except Exception as exc:
        logger.error("Job failed: %s", exc)
        print(f"[{stamp}] ERROR: {exc}")


def start(cfg: dict) -> None:
    """
    Start the blocking scheduler.  This call does not return until the process
    receives SIGINT or SIGTERM.
    """
    send_time: str = cfg.get("send_time", "07:00")
    tz_name: str = cfg.get("timezone", "America/New_York")

    try:
        tz = pytz.timezone(tz_name)
    except pytz.exceptions.UnknownTimeZoneError:
        print(f"Unknown timezone '{tz_name}' — falling back to America/New_York.")
        tz = pytz.timezone("America/New_York")
        tz_name = "America/New_York"

    try:
        hour, minute = (int(x) for x in send_time.split(":"))
    except ValueError:
        print(f"Invalid send_time '{send_time}' — falling back to 07:00.")
        hour, minute = 7, 0

    scheduler = BlockingScheduler(timezone=tz)
    trigger = CronTrigger(hour=hour, minute=minute, timezone=tz)
    scheduler.add_job(_run_job, trigger, id="daily_clips", name="Daily Press Clips")

    topics_label = ", ".join(cfg.get("topics", [])) or "(none)"
    print("Daily Press Clips scheduler started.")
    print(f"  Send time : {hour:02d}:{minute:02d} {tz_name}")
    print(f"  Topics    : {topics_label}")
    print("Press Ctrl-C to stop.\n")

    def _shutdown(sig, frame):  # noqa: ANN001
        print("\nShutting down…")
        scheduler.shutdown(wait=False)
        sys.exit(0)

    signal.signal(signal.SIGINT, _shutdown)
    signal.signal(signal.SIGTERM, _shutdown)

    try:
        scheduler.start()
    except (KeyboardInterrupt, SystemExit):
        pass
