from datetime import date, datetime, timedelta, timezone as dt_timezone
from tempfile import TemporaryDirectory
from unittest.mock import patch

from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from rest_framework.authtoken.models import Token

from .models import CreatorDay, CreatorProfile, CreativeWork, StreakMilestone
from .streaks import activity_today, record_activity


@override_settings(PASSWORD_HASHERS=['django.contrib.auth.hashers.MD5PasswordHasher'])
class CreatorStreakTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user('creator', password='password')
        self.profile = CreatorProfile.objects.create(user=self.user, display_name='Creator', profile_type='creator')
        self.headers = {'HTTP_AUTHORIZATION': f'Token {Token.objects.create(user=self.user).key}'}
        self.start = date(2026, 11, 1)

    def record_days(self, count, upload=False, gap=None):
        for index in range(count):
            if index == gap:
                continue
            with patch('catalog.streaks.activity_today', return_value=self.start + timedelta(days=index)):
                record_activity(self.user)
                if upload:
                    CreativeWork.objects.create(creator=self.profile, title=f'Work {index}', work_type='poetry', file=f'works/day{index}.txt')

    def test_fifteen_days_and_combined_milestones_are_not_duplicated(self):
        self.record_days(15, upload=True)
        self.assertEqual(StreakMilestone.objects.count(), 2)
        self.assertEqual(sum(x.amount_etb for x in StreakMilestone.objects.all()), 900)
        self.assertTrue(all(x.status == 'pending' for x in StreakMilestone.objects.all()))
        with patch('catalog.streaks.activity_today', return_value=self.start + timedelta(days=14)):
            record_activity(self.user)
            CreativeWork.objects.create(creator=self.profile, title='Second upload', work_type='poetry', file='works/extra.txt')
        self.assertEqual(CreatorDay.objects.count(), 15)
        self.assertEqual(StreakMilestone.objects.count(), 2)

    def test_thirty_day_run_has_non_overlapping_blocks(self):
        self.record_days(30)
        blocks = list(StreakMilestone.objects.order_by('start_date'))
        self.assertEqual(len(blocks), 2)
        self.assertEqual(blocks[1].start_date, blocks[0].end_date + timedelta(days=1))

    def test_gap_breaks_a_run_and_fourteen_days_is_not_enough(self):
        self.record_days(14)
        self.assertEqual(StreakMilestone.objects.count(), 0)
        CreatorDay.objects.all().delete()
        self.record_days(16, gap=7)
        self.assertEqual(StreakMilestone.objects.count(), 0)

    def test_calendar_is_owned_read_only_get_and_server_dated_post(self):
        self.assertEqual(self.client.get('/creator/streaks/').status_code, 401)
        with patch('catalog.streaks.activity_today', return_value=self.start):
            self.assertEqual(self.client.get('/creator/streaks/?month=2026-11', **self.headers).json()['days'], [])
            response = self.client.post('/creator/streaks/?month=2026-11', {'day': '2000-01-01'}, **self.headers)
            self.assertEqual(response.json()['days'], [{'date': '2026-11-01', 'login': True, 'upload': False}])
            self.assertIn('no-store', response['Cache-Control'])
            self.assertEqual(response.json()['loginStreak'], 1)
        other = User.objects.create_user('listener')
        CreatorProfile.objects.create(user=other, display_name='Listener')
        auth = {'HTTP_AUTHORIZATION': f'Token {Token.objects.create(user=other).key}'}
        self.assertEqual(self.client.get('/creator/streaks/', **auth).status_code, 403)
        self.assertEqual(self.client.get('/creator/streaks/?month=wrong', **self.headers).status_code, 400)
        self.assertEqual(self.client.delete('/creator/streaks/', **self.headers).status_code, 405)

    def test_sign_in_and_real_upload_record_separate_activity(self):
        with TemporaryDirectory() as directory, override_settings(MEDIA_ROOT=directory), patch('catalog.streaks.activity_today', return_value=self.start):
            self.client.post('/auth/sign-in/', {'identifier': 'creator', 'password': 'password'}, content_type='application/json')
            entry = CreatorDay.objects.get(creator=self.profile)
            self.assertTrue(entry.logged_in)
            self.assertEqual(entry.works.count(), 0)
            rejected = self.client.post('/works/upload/', {'title': 'Invalid'}, **self.headers)
            self.assertEqual(rejected.status_code, 400)
            self.assertEqual(entry.works.count(), 0)
            created = self.client.post('/works/upload/', {'title': 'Original poem', 'workType': 'poetry', 'file': SimpleUploadedFile('poem.txt', b'Original words', content_type='text/plain')}, **self.headers)
            self.assertEqual(created.status_code, 201)
            self.assertEqual(entry.works.count(), 1)

    def test_admin_award_requires_originality_and_valid_evidence(self):
        self.record_days(15, upload=True)
        milestone = StreakMilestone.objects.get(kind='upload')
        milestone.status = 'awarded'
        with self.assertRaises(ValidationError):
            milestone.full_clean()
        milestone.original_work_confirmed = True
        milestone.full_clean()
        admin = User.objects.create_superuser('admin', 'admin@example.test', 'password')
        self.client.force_login(admin)
        url = f'/admin/catalog/streakmilestone/{milestone.pk}/change/'
        response = self.client.post(url, {'status': 'awarded', 'original_work_confirmed': 'on', 'review_notes': 'Reviewed the linked originals.', '_save': 'Save'})
        self.assertEqual(response.status_code, 302)
        milestone.refresh_from_db()
        self.assertEqual(milestone.reviewed_by, admin)
        self.assertEqual(milestone.status, 'awarded')
        self.assertIsNotNone(milestone.reviewed_at)
        CreativeWork.objects.all().update(published=False)
        with self.assertRaises(ValidationError):
            milestone.full_clean()

    def test_timezone_rolls_over_at_addis_midnight(self):
        with patch('catalog.streaks.timezone.now', return_value=datetime(2026, 11, 19, 21, 1, tzinfo=dt_timezone.utc)):
            self.assertEqual(activity_today(), date(2026, 11, 20))

    def test_client_clock_headers_and_dates_cannot_advance_activity(self):
        with patch('catalog.streaks.activity_today', return_value=self.start):
            for client_day in ('2000-01-01', '2040-12-31', '2026-11-15'):
                response = self.client.post('/creator/streaks/', {'day': client_day, 'today': client_day, 'upload': True, 'loginStreak': 15}, HTTP_DATE=client_day, HTTP_X_TIMEZONE='Pacific/Kiritimati', **self.headers)
                self.assertEqual(response.status_code, 200)
                self.assertEqual(response.json()['today'], '2026-11-01')
                self.assertEqual(response.json()['month'], '2026-11')
                self.assertEqual(response.json()['loginStreak'], 1)
                self.assertEqual(response.json()['uploadStreak'], 0)
            self.assertEqual(self.client.post('/creator/streaks/?month=2040-12', **self.headers).status_code, 400)
        self.assertEqual(CreatorDay.objects.filter(creator=self.profile).count(), 1)
        self.assertEqual(StreakMilestone.objects.count(), 0)

    def test_onboarding_is_flagged_for_new_profiles_not_returning_login(self):
        for kind in ('listener', 'creator'):
            payload = {'displayName': 'New person', 'username': f'new_{kind}', 'email': f'{kind}@example.test', 'profileType': kind, 'password': 'NewPassphrase!476', 'confirmPassword': 'NewPassphrase!476'}
            created = self.client.post('/auth/sign-up/', payload, content_type='application/json')
            self.assertEqual(created.status_code, 200)
            self.assertTrue(created.json()['showOnboarding'])
            self.assertEqual(created.json()['user']['profileType'], kind)
            returning = self.client.post('/auth/sign-in/', {'identifier': payload['username'], 'password': payload['password']}, content_type='application/json')
            self.assertFalse(returning.json()['showOnboarding'])

    def test_account_type_switch_flags_the_new_role_guide_once(self):
        response = self.client.post('/auth/profile/', {'profileType': 'listener'}, content_type='application/json', **self.headers)
        self.assertTrue(response.json()['showOnboarding'])
        response = self.client.post('/auth/profile/', {'profileType': 'listener'}, content_type='application/json', **self.headers)
        self.assertFalse(response.json()['showOnboarding'])
