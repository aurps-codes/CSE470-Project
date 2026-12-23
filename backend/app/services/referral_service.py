import secrets

from app import config
from app.exceptions import AppError
from app.models import discount_credit as credit_model
from app.models import referral as referral_model
from app.models import user as user_model
from app.models.discount_credit import DiscountCredit
from app.models.referral import Referral

CODE_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
REFERRAL_ROLES = ("student", "teacher")


def normalize_code(code):
    return "".join((code or "").split()).upper()


def _new_code(full_name):
    letters = "".join(char for char in full_name.upper() if "A" <= char <= "Z")[:4] or "TN"
    return letters + "".join(secrets.choice(CODE_ALPHABET) for _ in range(4))


def get_or_create_code(user):
    if user.get("referral_code"):
        return user["referral_code"]

    for _ in range(10):
        if user_model.set_referral_code(user["_id"], _new_code(user["full_name"])):
            break
        if user_model.find_by_id(user["_id"]).get("referral_code"):
            break
    else:
        raise AppError("Could not create a referral code. Please try again.", 500)

    return user_model.find_by_id(user["_id"])["referral_code"]


def find_referrer(code):
    code = normalize_code(code)
    referrer = user_model.find_by_referral_code(code) if code else None
    if referrer is None or referrer["role"] not in REFERRAL_ROLES or not referrer["is_verified"]:
        raise AppError("This referral code is not valid.", 404)
    return referrer


def check_code(code):
    referrer = find_referrer(code)
    return {
        "code": referrer["referral_code"],
        "referrer_name": referrer["full_name"].split()[0],
        "credit_amount": config.REFERRAL_CREDIT_AMOUNT,
    }


def referrer_for_signup(code, role):
    if not normalize_code(code):
        return None
    if role not in REFERRAL_ROLES:
        raise AppError("Referral codes can only be used for student and teacher accounts.", 400)
    return find_referrer(code)


def record_referral(user):
    referrer_id = user.get("referred_by")
    if referrer_id is None:
        return
    referrer = user_model.find_by_id(referrer_id)
    if referrer is None:
        return
    referral_model.insert_referral(Referral(referrer_id, user, referrer.get("referral_code")))


def reward_first_payment(user_id):
    referral = referral_model.find_by_referred(user_id)
    if referral is None or referral["status"] != "pending":
        return False

    amount = config.REFERRAL_CREDIT_AMOUNT
    if not referral_model.mark_rewarded(referral["_id"], amount):
        return False

    referrer = user_model.find_by_id(referral["referrer_id"])
    referrer_name = referrer["full_name"] if referrer else "a friend"
    credit_model.insert_credits(
        [
            DiscountCredit(
                referral["referrer_id"],
                amount,
                f"Referral bonus: {referral['referred_name']} made their first payment",
                referral["_id"],
            ),
            DiscountCredit(user_id, amount, f"Welcome bonus: you joined with {referrer_name}'s code", referral["_id"]),
        ]
    )
    return True


def apply_credit(user_id, price):
    applied = 0
    for credit in credit_model.find_available(user_id):
        if applied >= price:
            break
        take = min(credit["remaining"], price - applied)
        if credit_model.take_from(credit["_id"], take):
            applied += take
    return applied


def get_overview(user):
    code = get_or_create_code(user)
    referrals = referral_model.find_by_referrer(user["_id"])
    credits = credit_model.find_by_user(user["_id"])

    referred_by = None
    my_referral = referral_model.find_by_referred(user["_id"])
    if my_referral is not None:
        referrer = user_model.find_by_id(my_referral["referrer_id"])
        referred_by = {
            "name": referrer["full_name"] if referrer else "A former user",
            "status": my_referral["status"],
        }

    rewarded = sum(1 for referral in referrals if referral["status"] == "rewarded")
    return {
        "code": code,
        "share_link": f"{config.FRONTEND_URL}/register?ref={code}",
        "credit_amount": config.REFERRAL_CREDIT_AMOUNT,
        "balance": credit_model.balance_of(user["_id"]),
        "total_earned": sum(credit["amount"] for credit in credits),
        "invited": len(referrals),
        "rewarded": rewarded,
        "pending": len(referrals) - rewarded,
        "referrals": referrals,
        "credits": credits,
        "referred_by": referred_by,
        "demo_enabled": config.DEMO_TOOLS_ENABLED,
    }


def simulate_first_payment(user):
    if not config.DEMO_TOOLS_ENABLED:
        raise AppError("Not found.", 404)
    if not reward_first_payment(user["_id"]):
        raise AppError("Your account has no referral waiting for a first payment.", 400)
    return get_overview(user)
