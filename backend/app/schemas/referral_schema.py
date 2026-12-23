from datetime import datetime
from typing import List, Literal, Optional

from pydantic import BaseModel


class ReferralResponse(BaseModel):
    id: str
    referred_name: str
    referred_role: str
    status: Literal["pending", "rewarded"]
    credit_amount: Optional[int] = None
    created_at: datetime
    rewarded_at: Optional[datetime] = None


class DiscountCreditResponse(BaseModel):
    id: str
    amount: int
    remaining: int
    description: str
    created_at: datetime
    last_used_at: Optional[datetime] = None


class ReferredBy(BaseModel):
    name: str
    status: Literal["pending", "rewarded"]


class ReferralOverviewResponse(BaseModel):
    code: str
    share_link: str
    credit_amount: int
    balance: int
    total_earned: int
    invited: int
    rewarded: int
    pending: int
    referrals: List[ReferralResponse]
    credits: List[DiscountCreditResponse]
    referred_by: Optional[ReferredBy] = None
    demo_enabled: bool


class CodeCheckResponse(BaseModel):
    code: str
    referrer_name: str
    credit_amount: int
