from django.contrib.auth.signals import user_logged_in
from django.db.models.signals import post_save
from django.dispatch import receiver

from .models import CreativeWork


@receiver(user_logged_in)
def record_creator_login(sender, user, **kwargs):
    from .streaks import record_activity
    record_activity(user)


@receiver(post_save, sender=CreativeWork)
def record_creator_upload(sender, instance, created, raw=False, **kwargs):
    if created and not raw and instance.published and instance.file:
        from .streaks import record_activity
        record_activity(instance.creator.user, instance)
