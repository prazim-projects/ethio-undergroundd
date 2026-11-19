from datetime import timedelta
from io import StringIO
from unittest.mock import patch

from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.core.management import call_command
from django.test import TestCase, override_settings
from rest_framework.authtoken.models import Token

from .models import CreatorDay, CreatorProfile, CreativeWork, LeaderboardBonus, StreakFreeze, StreakMilestone
from .rewards import ROUND_ANCHOR, ranking, round_bounds, settle_completed_rounds, sync_streak
from .streaks import record_activity


@override_settings(PASSWORD_HASHERS=['django.contrib.auth.hashers.MD5PasswordHasher'])
class CreatorRewardTests(TestCase):
    def setUp(self):
        self.start = ROUND_ANCHOR
        self.user = User.objects.create_user('first', 'private@example.test', 'password')
        self.profile = CreatorProfile.objects.create(user=self.user, display_name='First creator', profile_type='creator')

    def seed(self, profile, start, count, login=True, upload=False):
        CreatorDay.objects.bulk_create([CreatorDay(creator=profile, day=start + timedelta(days=index), logged_in=login, uploaded=upload) for index in range(count)])

    def test_freeze_earned_at_thirty_preserves_run_but_not_progress_or_points(self):
        self.seed(self.profile, self.start, 30)
        before = sync_streak(self.profile, 'login', self.start + timedelta(days=29), persist=True)
        self.assertEqual((before['current'], before['freezes']), (30, 1))
        self.assertEqual(list(self.profile.streak_milestones.values_list('amount_etb', flat=True)), [300, 300])
        today = self.start + timedelta(days=31)
        with patch('catalog.streaks.activity_today', return_value=today):
            record_activity(self.user)
            record_activity(self.user)
        current = sync_streak(self.profile, 'login', today)
        self.assertEqual((current['current'], current['best'], current['progress'], current['freezes']), (31, 31, 1, 0))
        self.assertEqual(StreakFreeze.objects.get().used_on, self.start + timedelta(days=30))
        self.assertEqual(StreakMilestone.objects.count(), 2)
        self.assertEqual(ranking(self.start + timedelta(days=30), self.start + timedelta(days=30)), [])

    def test_sixty_active_days_earns_second_freeze_and_today_is_not_spent(self):
        self.seed(self.profile, self.start, 30)
        sync_streak(self.profile, 'login', self.start + timedelta(days=29), persist=True)
        self.seed(self.profile, self.start + timedelta(days=31), 30)
        today = self.start + timedelta(days=60)
        state = sync_streak(self.profile, 'login', today, persist=True)
        self.assertEqual((state['current'], state['freezes']), (60, 1))
        self.assertEqual(StreakMilestone.objects.count(), 4)
        self.assertEqual(StreakFreeze.objects.count(), 2)
        state = sync_streak(self.profile, 'login', today + timedelta(days=1), persist=True)
        self.assertEqual((state['current'], state['freezes']), (60, 1))
        sync_streak(self.profile, 'login', today + timedelta(days=3), persist=True)
        state = sync_streak(self.profile, 'login', today + timedelta(days=3), persist=True)
        self.assertEqual((state['current'], state['freezes'], state['best']), (0, 0, 60))
        self.assertEqual(StreakFreeze.objects.count(), 2)

    def test_broken_runs_do_not_combine_toward_freeze(self):
        self.seed(self.profile, self.start, 15)
        self.seed(self.profile, self.start + timedelta(days=16), 15)
        state = sync_streak(self.profile, 'login', self.start + timedelta(days=30), persist=True)
        self.assertEqual((state['current'], state['freezes']), (15, 0))
        self.assertEqual(list(self.profile.streak_milestones.values_list('sequence', flat=True)), [1, 1])

    def test_login_freeze_cannot_protect_upload_streak(self):
        self.seed(self.profile, self.start, 15, upload=True)
        self.seed(self.profile, self.start + timedelta(days=15), 15)
        today = self.start + timedelta(days=29)
        sync_streak(self.profile, 'login', today, persist=True)
        upload = sync_streak(self.profile, 'upload', today, persist=True)
        self.assertEqual((upload['current'], upload['freezes']), (0, 0))
        self.assertEqual(StreakFreeze.objects.filter(kind='login', used_on__isnull=True).count(), 1)
        self.assertEqual(StreakMilestone.objects.get(kind='upload').amount_etb, 600)

    def test_top_two_closed_round_tie_break_snapshot_and_no_duplicate_bonus(self):
        second = CreatorProfile.objects.create(user=User.objects.create_user('second'), display_name='Second creator', profile_type='creator')
        third = CreatorProfile.objects.create(user=User.objects.create_user('third'), display_name='Third creator', profile_type='creator')
        self.seed(self.profile, self.start, 15)
        self.seed(second, self.start, 10)
        CreatorDay.objects.filter(creator=second, day__lt=self.start + timedelta(days=5)).update(uploaded=True)
        self.seed(third, self.start, 14)
        self.assertEqual([row['creator_id'] for row in ranking(self.start, self.start + timedelta(days=14))], [second.pk, self.profile.pk, third.pk])
        self.assertEqual(settle_completed_rounds(self.start + timedelta(days=14)), 0)
        self.assertEqual(settle_completed_rounds(self.start + timedelta(days=15)), 1)
        self.assertEqual(settle_completed_rounds(self.start + timedelta(days=15)), 0)
        bonuses = list(LeaderboardBonus.objects.order_by('rank'))
        self.assertEqual([(b.creator_id, b.amount_etb, b.status) for b in bonuses], [(second.pk, 500, 'pending'), (self.profile.pk, 500, 'pending')])
        CreatorDay.objects.filter(creator=third).update(uploaded=True)
        settle_completed_rounds(self.start + timedelta(days=15))
        self.assertEqual(list(LeaderboardBonus.objects.order_by('rank').values_list('creator_id', flat=True)), [second.pk, self.profile.pk])
        self.assertEqual(round_bounds(self.start + timedelta(days=15)), (self.start + timedelta(days=15), self.start + timedelta(days=29)))
        self.assertEqual(ranking(self.start + timedelta(days=15), self.start + timedelta(days=29)), [])

    def test_public_board_has_no_private_identity_and_empty_round_has_no_winners(self):
        self.seed(self.profile, self.start, 1, upload=True)
        with patch('catalog.streaks.activity_today', return_value=self.start):
            response = self.client.get('/leaderboard/')
        self.assertEqual(response.status_code, 200)
        self.assertNotIn(self.user.email, response.content.decode())
        self.assertNotIn('token', response.content.decode().lower())
        self.assertEqual(response.json()['entries'][0]['score'], 2)
        self.assertIn('no-store', response['Cache-Control'])
        self.assertEqual(self.client.post('/leaderboard/').status_code, 405)
        self.profile.activity_days.all().delete()
        settle_completed_rounds(self.start + timedelta(days=15))
        self.assertEqual(LeaderboardBonus.objects.count(), 0)

    def test_bonus_originality_review_and_reviewer_recorded(self):
        self.seed(self.profile, self.start, 1)
        settle_completed_rounds(self.start + timedelta(days=15))
        bonus = LeaderboardBonus.objects.get()
        bonus.status = 'awarded'
        with self.assertRaises(ValidationError):
            bonus.full_clean()
        CreativeWork.objects.create(creator=self.profile, title='Original', work_type='poetry', file='works/original.txt')
        admin = User.objects.create_superuser('admin', 'admin@example.test', 'password')
        self.client.force_login(admin)
        response = self.client.post(f'/admin/catalog/leaderboardbonus/{bonus.pk}/change/', {'status': 'awarded', 'original_work_confirmed': 'on', 'review_notes': 'Reviewed original work.', '_save': 'Save'})
        self.assertEqual(response.status_code, 302)
        bonus.refresh_from_db()
        self.assertEqual((bonus.status, bonus.reviewed_by), ('awarded', admin))

    def test_daily_job_is_idempotent_and_freeze_inventory_cannot_be_posted(self):
        self.seed(self.profile, self.start, 30)
        with patch('catalog.streaks.activity_today', return_value=self.start + timedelta(days=30)):
            call_command('settle_creator_rewards', stdout=StringIO())
            call_command('settle_creator_rewards', stdout=StringIO())
            headers = {'HTTP_AUTHORIZATION': f'Token {Token.objects.create(user=self.user).key}'}
            response = self.client.post('/creator/streaks/', {'freezes': 100, 'amountEtb': 9999, 'day': '2040-01-01'}, **headers)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()['summaries']['login']['freezes'], 1)
        self.assertEqual(StreakFreeze.objects.count(), 1)
        self.assertEqual(LeaderboardBonus.objects.count(), 2)
