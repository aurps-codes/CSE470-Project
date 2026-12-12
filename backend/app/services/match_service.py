"""Scores how well a student's tuition request fits a teacher's offer.

Used by the dashboards to show "best matches first". These are plain functions
with no database access, so they are easy to test and to explain.

Score out of 100:
    subject is the same          40
    class level is the same      20
    preferred days overlap       up to 20 (share of the student's days the teacher also offers)
    time slot fits               10 (same slot, or either side is "Flexible")
    fee fits the budget          10 (fee <= budget), or 5 (at most 20% over budget)
"""

SUBJECT_POINTS = 40
LEVEL_POINTS = 20
DAY_POINTS = 20
TIME_POINTS = 10
BUDGET_POINTS = 10
NEAR_BUDGET_POINTS = 5
NEAR_BUDGET_RATIO = 1.2   # a fee up to 20% above the budget still gets some points


def score_pair(request, offer):
    """request: a student post, offer: a teacher post (both as stored in MongoDB).
    Returns (score, reasons), e.g. (85, ["Same subject", "Within budget", ...])."""
    score = 0
    reasons = []

    if request["subject_key"] == offer["subject_key"]:
        score += SUBJECT_POINTS
        reasons.append("Same subject")

    if request["class_level"] == offer["class_level"]:
        score += LEVEL_POINTS
        reasons.append("Same class level")

    wanted_days = set(request["preferred_days"])
    shared_days = wanted_days & set(offer["preferred_days"])
    if wanted_days and shared_days:
        score += round(DAY_POINTS * len(shared_days) / len(wanted_days))
        reasons.append(f"{len(shared_days)} of {len(wanted_days)} days match")

    times = {request["preferred_time"], offer["preferred_time"]}
    if len(times) == 1 or "Flexible" in times:
        score += TIME_POINTS
        reasons.append("Time slot fits")

    if offer["honorarium"] <= request["honorarium"]:
        score += BUDGET_POINTS
        reasons.append("Within budget")
    elif offer["honorarium"] <= request["honorarium"] * NEAR_BUDGET_RATIO:
        score += NEAR_BUDGET_POINTS
        reasons.append("Slightly over budget")

    return score, reasons


def best_score_for_offer(offer, my_requests):
    """A student looking at one teacher offer: how well does it fit their best request?"""
    best = (0, [])
    for request in my_requests:
        result = score_pair(request, offer)
        if result[0] > best[0]:
            best = result
    return best


def best_score_for_request(request, my_offers, verified_subject_keys):
    """A teacher looking at one student request: how well does it fit their best offer?

    A teacher who has not posted an offer yet is scored on the subject alone,
    so they still see requests for the subjects they are verified in."""
    best = (0, [])
    for offer in my_offers:
        result = score_pair(request, offer)
        if result[0] > best[0]:
            best = result

    if best[0] == 0 and request["subject_key"] in verified_subject_keys:
        best = (SUBJECT_POINTS, ["You are verified in this subject"])
    return best


def rank_by_score(posts, score_function, limit):
    """Scores every post, then returns the best `limit` as (post, score, reasons),
    highest score first and newest first when scores are equal."""
    scored = []
    for post in posts:
        score, reasons = score_function(post)
        if score > 0:
            scored.append((post, score, reasons))

    # Python's sort is stable: sort by date first, then by score
    scored.sort(key=lambda item: item[0]["created_at"], reverse=True)
    scored.sort(key=lambda item: item[1], reverse=True)
    return scored[:limit]
