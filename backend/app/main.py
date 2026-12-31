import asyncio
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app import config
from app.controllers import report_controller
from app.exceptions import AppError
from app.models.database import create_indexes
from app.models.faq import seed_default_faqs
from app.routes import (
    attendance_routes,
    auth_routes,
    calendar_routes,
    chatbot_routes,
    course_verification_routes,
    dashboard_routes,
    homework_routes,
    post_routes,
    review_routes,
    referral_routes,
    report_routes,
    room_routes,
    support_routes,
)

create_indexes()
seed_default_faqs()


@asynccontextmanager
async def lifespan(app):
    # Background job for the automatic progress reports (F17)
    task = asyncio.create_task(report_controller.run_auto_reports()) if config.REPORT_AUTO_ENABLED else None
    yield
    if task is not None:
        task.cancel()


app = FastAPI(title="TutorNest API", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[config.FRONTEND_URL],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(AppError)
def handle_app_error(request: Request, error: AppError):
    return JSONResponse(status_code=error.status_code, content={"detail": error.message})

#aurpita
app.include_router(auth_routes.router)

#rajesh
app.include_router(course_verification_routes.router)

#aishwarja
app.include_router(post_routes.router)

# role-based dashboards (student, teacher, parent, admin) - R3 / F3
app.include_router(dashboard_routes.router)

# homework: teachers assign, students submit, teachers mark - R2 / F2
app.include_router(homework_routes.router)

# AI chatbot (FAQ and website guide) - R12 / F12
app.include_router(chatbot_routes.router)

#aurpita - sprint 2
# conflict-free class scheduling with NagerAPI public holidays - R18 / F18
app.include_router(calendar_routes.router)
# students rate teachers - R10 / F10
app.include_router(review_routes.router)
# support tickets: users report problems, the admin replies - R7 / F7
app.include_router(support_routes.router)

# referrals: share a code, both users earn a discount credit - R15 / F15
app.include_router(referral_routes.router)

# video rooms (R9 / F9) and attendance check-in/out (R20 / F20) - Asir, sprint 2
app.include_router(room_routes.router)
app.include_router(attendance_routes.router)

# parent progress reports - R17 / F17
app.include_router(report_routes.router)
