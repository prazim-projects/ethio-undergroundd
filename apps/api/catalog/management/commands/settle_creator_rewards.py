from django.core.management.base import BaseCommand
from django.db import transaction
from catalog.models import CreatorProfile
from catalog.rewards import settle_completed_rounds, sync_streak
from catalog.streaks import activity_today


class Command(BaseCommand):
    help = "Apply earned freezes and create closed 15-day leaderboard bonus nominations. Schedule daily after Addis Ababa midnight."

    def handle(self, *args, **options):
        today = activity_today()
        for profile_id in CreatorProfile.objects.filter(profile_type="creator").values_list("pk", flat=True).iterator():
            with transaction.atomic():
                profile = CreatorProfile.objects.select_for_update().get(pk=profile_id)
                for kind in ("login", "upload"):
                    sync_streak(profile, kind, today, persist=True)
        count = settle_completed_rounds(today)
        self.stdout.write(f"Finalized {count} leaderboard rounds; freeze ledgers synchronized.")
