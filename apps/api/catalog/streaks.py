"""Server-owned creator activity and non-overlapping 15-day award nominations."""
from datetime import date, timedelta
from zoneinfo import ZoneInfo

from django.db import transaction
from django.http import JsonResponse
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import csrf_exempt

from .models import CreatorDay, CreatorProfile, LeaderboardRound
from .uploads import user_from_token
from .rewards import round_payload, settle_completed_rounds, sync_streak


def activity_today():
    return timezone.now().astimezone(ZoneInfo("Africa/Addis_Ababa")).date()


def record_activity(user, work=None):
    today = activity_today()
    with transaction.atomic():
        profile = CreatorProfile.objects.select_for_update().filter(user=user, profile_type="creator").first()
        if profile is None:
            return
        entry, _ = CreatorDay.objects.get_or_create(creator=profile, day=today)
        if work is None:
            if not entry.logged_in:
                entry.logged_in = True
                entry.save(update_fields=["logged_in"])
        elif work.creator_id == profile.pk and work.published and work.file:
            entry.works.add(work)
            if not entry.uploaded:
                entry.uploaded = True
                entry.save(update_fields=["uploaded"])
        for kind in ("login", "upload"):
            sync_streak(profile, kind, today, persist=True)


@csrf_exempt
@never_cache
def creator_streaks(request):
    if request.method not in {"GET", "POST"}:
        return JsonResponse({"error": "GET or POST required"}, status=405)
    try:
        user = user_from_token(request)
    except PermissionError as error:
        return JsonResponse({"error": str(error)}, status=401)
    profile = CreatorProfile.objects.filter(user=user, profile_type="creator").first()
    if profile is None:
        return JsonResponse({"error": "Creator account required"}, status=403)
    today = activity_today()
    try:
        month = date.fromisoformat(request.GET.get("month", today.strftime("%Y-%m")) + "-01")
    except (TypeError, ValueError):
        return JsonResponse({"error": "month must use YYYY-MM"}, status=400)
    if month > today.replace(day=1):
        return JsonResponse({"error": "Future months are not available"}, status=400)
    if request.method == "POST":
        record_activity(user)
        settle_completed_rounds(today)
    entries = profile.activity_days.prefetch_related("works").all()
    login_days, upload_days, calendar = [], [], []
    for entry in entries:
        upload = entry.uploaded
        if entry.logged_in:
            login_days.append(entry.day)
        if upload:
            upload_days.append(entry.day)
        if entry.day.year == month.year and entry.day.month == month.month:
            calendar.append({"date": entry.day.isoformat(), "login": entry.logged_in, "upload": upload})
    milestones = [{"id": item.pk, "kind": item.kind, "startDate": item.start_date.isoformat(),
                   "endDate": item.end_date.isoformat(), "amountEtb": item.amount_etb, "status": item.status, "sequence": item.sequence}
                  for item in profile.streak_milestones.all()[:100]]
    summaries = {kind: sync_streak(profile, kind, today) for kind in ("login", "upload")}
    bonuses = [{"id": item.pk, "rank": item.rank, "score": item.score, "amountEtb": item.amount_etb, "status": item.status,
                "startDate": item.round.start_date.isoformat(), "endDate": item.round.end_date.isoformat()}
               for item in profile.leaderboard_bonuses.select_related("round").all()[:24]]
    return JsonResponse({"today": today.isoformat(), "timezone": "Africa/Addis_Ababa", "month": month.strftime("%Y-%m"),
                         "days": calendar, "loginStreak": summaries["login"]["current"], "uploadStreak": summaries["upload"]["current"],
                         "summaries": summaries, "milestones": milestones, "bonuses": bonuses,
                         "week": [{"date": (today - timedelta(days=index)).isoformat(), "login": today - timedelta(days=index) in login_days,
                                   "upload": today - timedelta(days=index) in upload_days, "loginFrozen": (today - timedelta(days=index)).isoformat() in summaries["login"]["frozenDates"], "uploadFrozen": (today - timedelta(days=index)).isoformat() in summaries["upload"]["frozenDates"]} for index in range(6, -1, -1)]})


@never_cache
def leaderboard(request):
    if request.method != "GET":
        return JsonResponse({"error": "GET required"}, status=405)
    payload = round_payload(activity_today())
    latest = LeaderboardRound.objects.filter(finalized_at__isnull=False).first()
    payload["lastRound"] = None if latest is None else {"startDate": latest.start_date.isoformat(), "endDate": latest.end_date.isoformat(),
        "winners": [{"displayName": bonus.creator.display_name, "rank": bonus.rank, "score": bonus.score, "amountEtb": bonus.amount_etb, "status": bonus.status}
                    for bonus in latest.bonuses.select_related("creator").order_by("rank")]}
    return JsonResponse(payload)
