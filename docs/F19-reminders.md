# F19 Reminders and notification center (Sprint 3)

In-app and email reminders for classes, payments and approvals. OTP emails belong to F1 and are not changed.

## What sends a reminder

| Event | Who | When |
|---|---|---|
| Upcoming class | Teacher and student | Within 24 hours of the start |
| Class starting soon | Teacher and student | Within 1 hour of the start |
| Course approved / rejected | Teacher | When the admin decides |
| Payment due / received | Whoever the payment feature names | When that feature calls F19 (below) |

Cancelled classes get no reminder. Nobody gets the same reminder twice.

## For the payment feature (F5)

Nothing in F19 needs to change. Call one of these from the payment service:

```python
from app.services import notification_service

# a payment is waiting (safe to call every day: one reminder per due date)
notification_service.remind_payment_due(user_id, payment_id, amount, due_date)   # due_date: datetime.date

# a payment succeeded
notification_service.notify_payment_received(user_id, payment_id, amount)
```

Pass `link="/payments"` once that page exists, so "Open" goes there.
Something still has to call `remind_payment_due`: only the payment feature knows which payments are unpaid.

## Code (MVC)

| Part | File |
|---|---|
| Model: Notification | `models/notification.py` (collection `notifications`) |
| Logic | `services/notification_service.py` |
| Controller: NotificationController | `controllers/notification_controller.py` |
| Routes | `routes/notification_routes.py` |
| Background job (every minute) | `services/reminder_job.py` |
| Email | `send_reminder_email` in `services/email_service.py` |
| View: NotificationCenter | `pages/NotificationCenterPage.jsx` |

## API

| Method and URL | Does |
|---|---|
| `GET /api/notifications` | My latest 50 reminders and the unread count |
| `GET /api/notifications/unread-count` | Number shown in the menu |
| `POST /api/notifications/{id}/read` | Mark one as read |
| `POST /api/notifications/read-all` | Mark all as read |

## Email

Uses the SMTP settings in `backend/.env`. If they are blank, the email is printed in the backend terminal.
Demo accounts (`@example.com`) are always printed, as they have no mailbox.

## Limits

- Reminders are only created and emailed while the backend is running.
- A failed email is not sent again; the in-app notification is still there.

## Show it

```
python -m scripts.seed_demo
python -m scripts.seed_reminder_demo                          # for demo student Sara
python -m scripts.seed_reminder_demo --student you@mail.com   # your own student account, real email
python -m scripts.seed_reminder_demo --remove
python -m unittest discover tests -v
```
