# F9 Video classroom and F20 Attendance (Sprint 2)

Both work on the classes a teacher schedules with F18 (`class_sessions`).

## What each role can do

| Role | Video room (F9) | Attendance (F20) |
|---|---|---|
| Teacher / student of the class | Join, share screen, chat | Check in and check out |
| Linked parent | No | View only |
| Anyone else | No | No ("Class not found") |

## Rules

| Action | When it is allowed (class 17:00 to 18:00) |
|---|---|
| Join the room | 16:50 to 18:15 |
| Check in | 16:50 to 18:00 |
| Check out | 17:50 to 20:00, after checking in |
| Class **completed** | teacher and student have both checked in **and** out |

The numbers are settings in `backend/app/config.py`.

## Code (MVC)

| Part | F9 (video room) | F20 (attendance) |
|---|---|---|
| Model | `models/class_room.py` (`class_rooms`) | `models/attendance.py` (`attendance`) |
| Service | `services/room_service.py` | `services/attendance_service.py` |
| Controller | `controllers/room_controller.py` | `controllers/attendance_controller.py` |
| Routes | `routes/room_routes.py` | `routes/attendance_routes.py` |
| View | `pages/VideoRoomPage.jsx`, `components/JitsiMeeting.jsx` | `pages/AttendancePage.jsx` |

## API

| Method and URL | Does |
|---|---|
| `POST /api/rooms/{class_id}/join` | Returns the Jitsi room of the class |
| `GET /api/attendance` | My classes with attendance and a summary |
| `GET /api/attendance/{class_id}` | One class |
| `POST /api/attendance/{class_id}/check-in` | Check in |
| `POST /api/attendance/{class_id}/check-out` | Check out |

## Design decisions

- **Third-party API:** the Jitsi Meet IFrame API gives video, audio, screen sharing and in-room chat.
- **Private rooms:** each class gets a random room name, which the backend gives only to that teacher and student.
- **Attendance has its own collection.** `class_sessions.status` stays `scheduled`, because the calendar,
  reviews (F10) and the double-booking indexes rely on it.

## Limits

- The public server `meet.jit.si` is meant for trying things out: an embedded call may be cut off after a few
  minutes. The page has an "open in a new tab" link, and `JITSI_DOMAIN` in `.env` can point to another server.
- Anyone who is given the room link can enter that Jitsi room, so it should not be shared.

## Run

```
python -m scripts.seed_demo          # demo accounts
python -m scripts.seed_class_demo    # a Tariq + Sara class happening now (about 9 minutes)
python -m unittest discover tests -v
```
