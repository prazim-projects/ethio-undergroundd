"""Server-owned reward policy, freeze ledger, and closed-round snapshots."""
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from django.db import transaction
from django.db.models import Count, Q, F
from django.utils import timezone

from .models import CreatorDay, CreatorProfile, LeaderboardBonus, LeaderboardRound, StreakFreeze, StreakMilestone

ROUND_ANCHOR = date(2026, 11, 19)
REWARDS = {"login": 300, "upload": 600}
TIMEZONE = ZoneInfo("Africa/Addis_Ababa")


def round_bounds(today):
    start = ROUND_ANCHOR + timedelta(days=((today - ROUND_ANCHOR).days // 15) * 15)
    return start, start + timedelta(days=14)


def activity_dates(profile, kind):
    query = profile.activity_days.filter(logged_in=True) if kind == "login" else profile.activity_days.filter(uploaded=True)
    return set(query.values_list("day", flat=True))


def sync_streak(profile, kind, today, *, persist=False):
    active = {day for day in activity_dates(profile, kind) if day <= today}
    freezes = list(profile.streak_freezes.filter(kind=kind).select_related("milestone"))
    run, best = [], 0
    if active:
        cursor = min(active)
        while cursor <= today:
            if cursor in active:
                run.append(cursor)
                best = max(best, len(run))
                if persist and len(run) % 15 == 0:
                    sequence = len(run) // 15
                    milestone, _ = StreakMilestone.objects.get_or_create(
                        creator=profile, kind=kind, start_date=run[-15],
                        defaults={"end_date": cursor, "sequence": sequence, "amount_etb": REWARDS[kind]})
                    if milestone.sequence != sequence:
                        milestone.sequence = sequence
                        milestone.save(update_fields=["sequence"])
                    if sequence % 2 == 0:
                        gift, created = StreakFreeze.objects.get_or_create(milestone=milestone, defaults={"creator": profile, "kind": kind})
                        if created:
                            freezes.append(gift)
            elif cursor < today and run:
                protection = next((gift for gift in freezes if gift.used_on == cursor), None)
                if protection is None:
                    protection = next((gift for gift in freezes if gift.used_on is None and gift.milestone.end_date < cursor), None)
                    if protection is not None:
                        if persist:
                            protection.used_on = cursor
                            protection.save(update_fields=["used_on"])
                        else:
                            # Preview only: GET must never mutate the reward ledger.
                            protection.used_on = cursor
                if protection is None:
                    run = []
            cursor += timedelta(days=1)
    return {"current": len(run), "best": best, "progress": len(run) % 15,
            "daysToNext": 15 - len(run) % 15, "freezes": sum(gift.used_on is None for gift in freezes),
            "frozenDates": [gift.used_on.isoformat() for gift in freezes if gift.used_on is not None],
            "rewardEtb": REWARDS[kind]}


def ranking(start, end):
    query = CreatorDay.objects.filter(day__range=(start, end), creator__profile_type="creator", creator__user__is_active=True)
    rows = query.values("creator_id", "creator__display_name", "creator__public_id", "creator__avatar", "creator__user__username").annotate(
        login_days=Count("pk", filter=Q(logged_in=True)), upload_days=Count("pk", filter=Q(uploaded=True))
    ).annotate(score=F("login_days") + F("upload_days")).filter(score__gt=0).order_by("-score", "-upload_days", "creator_id")
    return list(rows[:100])


def settle_completed_rounds(today):
    """Create reviewable bonus nominations exactly once; never transfer money."""
    start = ROUND_ANCHOR
    settled = 0
    finalized = set(LeaderboardRound.objects.filter(finalized_at__isnull=False).values_list("start_date", flat=True))
    while start + timedelta(days=14) < today:
        end = start + timedelta(days=14)
        if start in finalized:
            start += timedelta(days=15)
            continue
        with transaction.atomic():
            round_, _ = LeaderboardRound.objects.get_or_create(start_date=start, defaults={"end_date": end})
            round_ = LeaderboardRound.objects.select_for_update().get(pk=round_.pk)
            if round_.finalized_at is None:
                for rank, row in enumerate(ranking(start, end)[:2], 1):
                    LeaderboardBonus.objects.get_or_create(round=round_, rank=rank, defaults={
                        "creator_id": row["creator_id"], "score": row["score"], "login_days": row["login_days"],
                        "upload_days": row["upload_days"], "amount_etb": 500})
                round_.finalized_at = timezone.now()
                round_.save(update_fields=["finalized_at"])
                settled += 1
        start += timedelta(days=15)
    return settled


def round_payload(today):
    start, end = round_bounds(today)
    closes = datetime.combine(end + timedelta(days=1), time.min, TIMEZONE)
    now = timezone.now()
    # Days are server-authoritative; never send a negative timer under a clock adjustment.
    return {"startDate": start.isoformat(), "endDate": end.isoformat(), "closesAt": closes.isoformat(),
            "serverNow": now.isoformat(), "secondsRemaining": max(0, int((closes - now).total_seconds())),
            "bonusEtb": 500, "scoring": "One point per login day plus one point per upload day; maximum two points a day.",
            "entries": [{"rank": index, "creatorId": row["creator_id"], "displayName": row["creator__display_name"],
                         "publicId": str(row["creator__public_id"]), "username": row["creator__user__username"], "avatar": row["creator__avatar"],
                         "score": row["score"], "loginDays": row["login_days"], "uploadDays": row["upload_days"]}
                        for index, row in enumerate(ranking(start, min(end, today)), 1)]}
