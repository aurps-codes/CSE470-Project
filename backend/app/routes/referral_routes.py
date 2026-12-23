from fastapi import APIRouter, Depends

from app.controllers import referral_controller
from app.controllers.dependencies import require_student_or_teacher
from app.schemas.referral_schema import CodeCheckResponse, ReferralOverviewResponse

router = APIRouter(prefix="/api/referrals", tags=["Referrals"])


@router.get("/me", response_model=ReferralOverviewResponse)
def get_overview(user=Depends(require_student_or_teacher)):
    return referral_controller.get_overview(user)


@router.get("/codes/{code}", response_model=CodeCheckResponse)
def check_code(code: str):
    return referral_controller.check_code(code)


@router.post("/demo/first-payment", response_model=ReferralOverviewResponse)
def simulate_first_payment(user=Depends(require_student_or_teacher)):
    return referral_controller.simulate_first_payment(user)
