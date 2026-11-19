from django.db import migrations


def backfill(apps, schema_editor):
    Day = apps.get_model("catalog", "CreatorDay")
    Milestone = apps.get_model("catalog", "StreakMilestone")
    Day.objects.filter(works__isnull=False).update(uploaded=True)
    # Preserve previously recorded awards at their old 500 ETB value.
    Milestone.objects.filter(status="awarded").update(amount_etb=500)
    Milestone.objects.exclude(status="awarded").filter(kind="login").update(amount_etb=300)
    Milestone.objects.exclude(status="awarded").filter(kind="upload").update(amount_etb=600)


class Migration(migrations.Migration):
    dependencies = [("catalog", "0012_leaderboardround_creatorday_uploaded_and_more")]
    operations = [migrations.RunPython(backfill, migrations.RunPython.noop)]
