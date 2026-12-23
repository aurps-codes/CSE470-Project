from app.models.discount_credit import DiscountCredit
from app.models.referral import Referral
from app.services import referral_service


def _to_response(overview):
    return {
        **overview,
        "referrals": [Referral.to_public(referral) for referral in overview["referrals"]],
        "credits": [DiscountCredit.to_public(credit) for credit in overview["credits"]],
    }


def get_overview(user):
    return _to_response(referral_service.get_overview(user))


def check_code(code):
    return referral_service.check_code(code)


def simulate_first_payment(user):
    return _to_response(referral_service.simulate_first_payment(user))
