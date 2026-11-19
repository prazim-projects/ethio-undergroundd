import uuid

from django.db import models
from django.contrib.auth.models import User


class CreatorProfile(models.Model):
    class ProfileType(models.TextChoices):
        LISTENER = "listener", "Regular user"
        CREATOR = "creator", "Creator"

    user = models.OneToOneField(User, related_name="creator_profile", on_delete=models.CASCADE)
    public_id = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    display_name = models.CharField(max_length=160)
    profile_type = models.CharField(max_length=16, choices=ProfileType.choices, default=ProfileType.LISTENER)
    bio = models.TextField(blank=True)
    location = models.CharField(max_length=120, blank=True)
    disciplines = models.JSONField(default=list, blank=True)
    avatar = models.ImageField(upload_to="avatars/", null=True, blank=True)

    def __str__(self) -> str:
        return self.display_name


class CreativeWork(models.Model):
    class WorkType(models.TextChoices):
        MUSIC = "music", "Music"
        PHOTOGRAPHY = "photography", "Photography"
        VISUAL_ART = "visual_art", "Visual art"
        VIDEOGRAPHY = "videography", "Videography"
        POETRY = "poetry", "Poetry"
        OTHER = "other", "Other"

    creator = models.ForeignKey(CreatorProfile, related_name="works", on_delete=models.CASCADE)
    title = models.CharField(max_length=220)
    work_type = models.CharField(max_length=32, choices=WorkType.choices)
    description = models.TextField(blank=True)
    file = models.FileField(upload_to="works/%Y/%m/")
    thumbnail = models.ImageField(upload_to="work-thumbnails/%Y/%m/", null=True, blank=True)
    is_payable = models.BooleanField(default=False)
    price_etb = models.DecimalField(max_digits=8, decimal_places=2, default=0)
    play_count = models.PositiveIntegerField(default=0)
    download_count = models.PositiveIntegerField(default=0)
    published = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return self.title


class WorkComment(models.Model):
    work = models.ForeignKey(CreativeWork, related_name="comments", on_delete=models.CASCADE)
    author = models.ForeignKey(User, related_name="work_comments", on_delete=models.CASCADE)
    body = models.TextField(max_length=1000)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ["-created_at", "-id"]


class UploadSession(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    creator = models.ForeignKey(CreatorProfile, on_delete=models.CASCADE)
    filename = models.CharField(max_length=255)
    content_type = models.CharField(max_length=100)
    work_type = models.CharField(max_length=32)
    size = models.PositiveBigIntegerField()
    offset = models.PositiveBigIntegerField(default=0)
    # Retain the completed work so a lost completion response can be retried safely.
    work = models.ForeignKey(CreativeWork, null=True, blank=True, on_delete=models.SET_NULL)
    created_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField(db_index=True)


class MutationReceipt(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    key = models.CharField(max_length=128)
    operation = models.CharField(max_length=240)
    fingerprint = models.CharField(max_length=64)
    payload = models.JSONField(null=True)
    status = models.PositiveSmallIntegerField(default=200)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["user", "key"], name="unique_user_mutation_key")]


class CreatorDay(models.Model):
    creator = models.ForeignKey(CreatorProfile, on_delete=models.CASCADE, related_name="activity_days")
    day = models.DateField()
    logged_in = models.BooleanField(default=False)
    uploaded = models.BooleanField(default=False)
    works = models.ManyToManyField(CreativeWork, blank=True, related_name="activity_days")

    class Meta:
        constraints = [models.UniqueConstraint(fields=["creator", "day"], name="unique_creator_activity_day")]
        ordering = ["day"]


class StreakMilestone(models.Model):
    class Kind(models.TextChoices):
        LOGIN = "login", "Login"
        UPLOAD = "upload", "Upload"

    class Status(models.TextChoices):
        PENDING = "pending", "Pending review"
        AWARDED = "awarded", "Award recorded"
        REJECTED = "rejected", "Rejected"

    creator = models.ForeignKey(CreatorProfile, on_delete=models.CASCADE, related_name="streak_milestones")
    kind = models.CharField(max_length=10, choices=Kind.choices)
    start_date = models.DateField()
    end_date = models.DateField()
    sequence = models.PositiveIntegerField(default=1)
    amount_etb = models.PositiveIntegerField(default=300)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.PENDING)
    original_work_confirmed = models.BooleanField(default=False, help_text="Confirm that you reviewed this creator's work and found it original before recording an award.")
    review_notes = models.TextField(blank=True)
    reviewed_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL)
    reviewed_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["creator", "kind", "start_date"], name="unique_creator_streak_block")]
        ordering = ["-end_date", "kind"]

    def clean(self):
        from django.core.exceptions import ValidationError
        from datetime import timedelta
        if self.end_date < self.start_date + timedelta(days=14):
            raise ValidationError("A milestone requires at least 15 active days.")
        if self.status == self.Status.AWARDED:
            if not self.original_work_confirmed:
                raise ValidationError("Review the original work and confirm originality before awarding.")
            if not self.creator.works.filter(published=True).exists():
                raise ValidationError("There must be published original work to review before awarding.")
            days = CreatorDay.objects.filter(creator=self.creator, day__range=(self.start_date, self.end_date))
            days = days.filter(logged_in=True) if self.kind == self.Kind.LOGIN else days.filter(works__published=True)
            active = set(days.values_list("day", flat=True).distinct())
            protected = set(StreakFreeze.objects.filter(creator=self.creator, kind=self.kind, used_on__range=(self.start_date, self.end_date)).values_list("used_on", flat=True))
            span = {self.start_date + timedelta(days=index) for index in range((self.end_date - self.start_date).days + 1)}
            if len(active) != 15 or not span.issubset(active | protected):
                raise ValidationError("This milestone no longer has 15 qualifying activity days.")


class StreakFreeze(models.Model):
    creator = models.ForeignKey(CreatorProfile, on_delete=models.CASCADE, related_name="streak_freezes")
    kind = models.CharField(max_length=10, choices=StreakMilestone.Kind.choices)
    milestone = models.OneToOneField(StreakMilestone, on_delete=models.CASCADE, related_name="freeze")
    used_on = models.DateField(null=True, blank=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["creator", "kind", "used_on"], name="unique_streak_freeze_day")]
        ordering = ["milestone__end_date", "id"]


class LeaderboardRound(models.Model):
    start_date = models.DateField(unique=True)
    end_date = models.DateField()
    finalized_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-start_date"]


class LeaderboardBonus(models.Model):
    round = models.ForeignKey(LeaderboardRound, on_delete=models.CASCADE, related_name="bonuses")
    creator = models.ForeignKey(CreatorProfile, on_delete=models.CASCADE, related_name="leaderboard_bonuses")
    rank = models.PositiveSmallIntegerField()
    score = models.PositiveIntegerField()
    login_days = models.PositiveSmallIntegerField()
    upload_days = models.PositiveSmallIntegerField()
    amount_etb = models.PositiveIntegerField(default=500)
    status = models.CharField(max_length=10, choices=StreakMilestone.Status.choices, default="pending")
    original_work_confirmed = models.BooleanField(default=False)
    review_notes = models.TextField(blank=True)
    reviewed_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL)
    reviewed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-round__start_date", "rank"]
        constraints = [models.UniqueConstraint(fields=["round", "rank"], name="unique_round_bonus_rank"),
                       models.UniqueConstraint(fields=["round", "creator"], name="unique_round_bonus_creator")]

    def clean(self):
        from django.core.exceptions import ValidationError
        if self.status == "awarded":
            if not self.original_work_confirmed or not self.round.finalized_at or self.rank not in (1, 2):
                raise ValidationError("Finalize the round and confirm originality before recording an award.")
            if not self.creator.works.filter(published=True).exists():
                raise ValidationError("Published original work must be available for review.")
