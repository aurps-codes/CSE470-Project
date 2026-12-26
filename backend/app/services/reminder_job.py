"""Background job of F19: while the server runs, it creates class reminders and
sends the waiting emails once a minute."""

import threading

from app import config
from app.services import notification_service


def run_once():
    notification_service.create_class_reminders()
    notification_service.send_pending_emails()


def start():
    """Start the job. Returns an Event; set() it to stop the job."""
    stop = threading.Event()

    def loop():
        while True:
            try:
                run_once()
            except Exception as error:   # keep running, try again next time
                print("Reminder job failed:", error)
            if stop.wait(config.REMINDER_CHECK_SECONDS):
                return

    threading.Thread(target=loop, daemon=True, name="reminders").start()
    return stop
