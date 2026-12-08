from datetime import timedelta

from django.test import TestCase, Client, override_settings
from django.contrib.auth.models import User
from django.core.management import call_command
from django.db import IntegrityError, transaction
from django.db.models import ProtectedError
from django.http import HttpRequest
from django.urls import reverse
from django.utils import timezone

from .error_views import custom_500
from .models import PracticeSession, Chord, UserProfile, Tab, UserChordProgress


class FretMateTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username='testuser', password='password')
        self.client = Client()
        self.client.login(username='testuser', password='password')

    def test_auth_protection(self):
        self.client.logout()
        response = self.client.get(reverse('dashboard'))
        self.assertEqual(response.status_code, 302)

    def test_logger_ajax(self):
        response = self.client.post(
            reverse('logger'),
            {
                'duration_minutes': 30,
                'focus_area': 'Chords',
                'notes': 'test notes'
            },
            HTTP_X_REQUESTED_WITH='XMLHttpRequest',
        )
        self.assertEqual(response.status_code, 201)
        self.assertTrue(PracticeSession.objects.filter(user=self.user).exists())

    def test_data_isolation(self):
        user2 = User.objects.create_user(username='user2', password='password')
        PracticeSession.objects.create(user=self.user, duration_minutes=10, focus_area='Chords')
        PracticeSession.objects.create(user=user2, duration_minutes=20, focus_area='Chords')
        self.assertEqual(PracticeSession.objects.filter(user=self.user).count(), 1)
        self.assertEqual(PracticeSession.objects.filter(user=user2).count(), 1)

    def test_songs_view(self):
        response = self.client.get(reverse('songs'))
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'songs.html')

    def test_add_song_post(self):
        chord = Chord.objects.create(name='TestChord', genre='Rock', difficulty='Easy', diagram_data={'frets': [0, 2, 2, 0, 0, 0]})
        response = self.client.post(reverse('songs'), {
            'title': 'My New Song',
            'artist': 'Awesome Band',
            'genre': 'Rock',
            'difficulty': 'Easy',
            'key': 'G',
            'associated_chords': [chord.id],
            'content': 'G   C\nTest song lyrics'
        })
        self.assertEqual(response.status_code, 302)
        self.assertTrue(Tab.objects.filter(title='My New Song', artist='Awesome Band').exists())

    def test_registration_with_email_and_role(self):
        self.client.logout()
        get_res = self.client.get(reverse('register'))
        self.assertNotIn('first_name', get_res.context['form'].fields)
        self.assertNotIn('last_name', get_res.context['form'].fields)

        response = self.client.post(reverse('register'), {
            'username': 'newguitarist',
            'email': 'carlos@example.com',
            'role': UserProfile.ROLE_GUITARIST,
            'password1': 'StrongP@ssw0rd123!',
            'password2': 'StrongP@ssw0rd123!',
        })
        self.assertEqual(response.status_code, 302)
        user = User.objects.get(username='newguitarist')
        self.assertEqual(user.email, 'carlos@example.com')
        self.assertEqual(user.profile.role, UserProfile.ROLE_GUITARIST)

    def test_registration_duplicate_email_rejected(self):
        User.objects.create_user(username='existing', email='unique@example.com', password='password123')
        self.client.logout()
        response = self.client.post(reverse('register'), {
            'username': 'differentuser',
            'email': 'unique@example.com',
            'role': UserProfile.ROLE_GUITARIST,
            'password1': 'StrongP@ssw0rd123!',
            'password2': 'StrongP@ssw0rd123!',
        })
        self.assertEqual(response.status_code, 200)
        self.assertFormError(response.context['form'], 'email', 'An account with this email address already exists.')

    def test_role_based_dashboard_dispatch(self):
        # Guitarist user dispatch
        self.user.profile.role = UserProfile.ROLE_GUITARIST
        self.user.profile.save()
        res_guitarist = self.client.get(reverse('dashboard'))
        self.assertRedirects(res_guitarist, reverse('dashboard_guitarist'))

        # Instructor user dispatch
        self.user.profile.role = UserProfile.ROLE_INSTRUCTOR
        self.user.profile.save()
        res_instructor = self.client.get(reverse('dashboard'))
        self.assertRedirects(res_instructor, reverse('dashboard_instructor'))

    def test_role_url_protection_blocks_guitarist(self):
        self.user.profile.role = UserProfile.ROLE_GUITARIST
        self.user.profile.save()
        # Guitarist attempts to access Instructor dashboard URL directly
        response = self.client.get(reverse('dashboard_instructor'))
        self.assertRedirects(response, reverse('dashboard_guitarist'))

    def test_user_profile_view_and_edit(self):
        # View profile
        get_res = self.client.get(reverse('profile'))
        self.assertEqual(get_res.status_code, 200)
        self.assertTemplateUsed(get_res, 'profile.html')

        # Edit profile details
        post_res = self.client.post(reverse('profile'), {
            'first_name': 'Brixel',
            'last_name': 'Dacumos',
            'email': 'biji.guitar@example.com',
            'contact_number': '+63 912 345 6789',
            'bio': 'Passionate acoustic and electric guitarist.',
            'skill_level': 'Intermediate',
            'weekly_goal_minutes': 180,
        })
        self.assertEqual(post_res.status_code, 302)
        self.user.refresh_from_db()
        self.assertEqual(self.user.first_name, 'Brixel')
        self.assertEqual(self.user.last_name, 'Dacumos')
        self.assertEqual(self.user.email, 'biji.guitar@example.com')
        self.assertEqual(self.user.profile.contact_number, '+63 912 345 6789')
        self.assertEqual(self.user.profile.skill_level, 'Intermediate')
        self.assertEqual(self.user.profile.weekly_goal_minutes, 180)

    def test_api_chord_progress_learning_and_mastered(self):
        chord = Chord.objects.create(name='D Major', genre='Pop', difficulty='Easy', diagram_data={'frets': [-1, -1, 0, 2, 3, 2]})
        # Mark as Learning
        res = self.client.post(reverse('api_chord_progress'), {
            'chord_id': chord.id,
            'status': 'Learning'
        }, content_type='application/json')
        self.assertEqual(res.status_code, 200)
        self.assertTrue(UserChordProgress.objects.filter(user=self.user, chord=chord, status='Learning').exists())

        # Update to Mastered
        res_mastered = self.client.post(reverse('api_chord_progress'), {
            'chord_id': chord.id,
            'status': 'Mastered'
        }, content_type='application/json')
        self.assertEqual(res_mastered.status_code, 200)
        self.assertTrue(UserChordProgress.objects.filter(user=self.user, chord=chord, status='Mastered').exists())

    def test_api_chord_progress_reset(self):
        chord = Chord.objects.create(name='E Minor', genre='Rock', difficulty='Easy', diagram_data={'frets': [0, 2, 2, 0, 0, 0]})
        UserChordProgress.objects.create(user=self.user, chord=chord, status='Learning')
        res_reset = self.client.post(reverse('api_chord_progress'), {
            'chord_id': chord.id,
            'status': 'None'
        }, content_type='application/json')
        self.assertEqual(res_reset.status_code, 200)
        self.assertFalse(UserChordProgress.objects.filter(user=self.user, chord=chord).exists())

    def test_instructor_student_detail_view(self):
        self.user.profile.role = UserProfile.ROLE_INSTRUCTOR
        self.user.profile.save()
        student = User.objects.create_user(username='student1', password='password123')
        PracticeSession.objects.create(user=student, duration_minutes=45, focus_area='Scales')

        response = self.client.get(reverse('instructor_student_detail', kwargs={'student_id': student.id}))
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'instructor_student_detail.html')
        self.assertContains(response, 'student1')

    def test_instructor_student_detail_blocked_for_guitarist(self):
        self.user.profile.role = UserProfile.ROLE_GUITARIST
        self.user.profile.save()
        student = User.objects.create_user(username='student2', password='password123')
        response = self.client.get(reverse('instructor_student_detail', kwargs={'student_id': student.id}))
        self.assertRedirects(response, reverse('dashboard_guitarist'))

    # ================= CORE FEATURE CRUD TESTS (VERTICAL SLICE) =================
    def test_get_practice_session(self):
        session = PracticeSession.objects.create(
            user=self.user,
            duration_minutes=45,
            focus_area='Scales',
            notes='Dorian mode practice'
        )
        response = self.client.get(reverse('get_practice_session', kwargs={'session_id': session.id}))
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data['status'], 'success')
        self.assertEqual(data['session']['duration_minutes'], 45)
        self.assertEqual(data['session']['focus_area'], 'Scales')
        self.assertEqual(data['session']['notes'], 'Dorian mode practice')

    def test_update_practice_session(self):
        session = PracticeSession.objects.create(
            user=self.user,
            duration_minutes=30,
            focus_area='Chords',
            notes='Initial chord drills'
        )
        response = self.client.post(
            reverse('update_practice_session', kwargs={'session_id': session.id}),
            {
                'duration_minutes': 60,
                'focus_area': 'Songs',
                'notes': 'Updated to full song rehearsal'
            },
            HTTP_X_REQUESTED_WITH='XMLHttpRequest'
        )
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data['status'], 'success')
        session.refresh_from_db()
        self.assertEqual(session.duration_minutes, 60)
        self.assertEqual(session.focus_area, 'Songs')
        self.assertEqual(session.notes, 'Updated to full song rehearsal')

    def test_delete_practice_session(self):
        session = PracticeSession.objects.create(
            user=self.user,
            duration_minutes=25,
            focus_area='Chords',
            notes='Session to be deleted'
        )
        self.assertTrue(PracticeSession.objects.filter(id=session.id).exists())
        response = self.client.post(
            reverse('delete_practice_session', kwargs={'session_id': session.id}),
            HTTP_X_REQUESTED_WITH='XMLHttpRequest'
        )
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data['status'], 'success')
        self.assertFalse(PracticeSession.objects.filter(id=session.id).exists())

    def test_practice_session_data_isolation_crud(self):
        other_user = User.objects.create_user(username='otherguitarist', password='password123')
        other_session = PracticeSession.objects.create(
            user=other_user,
            duration_minutes=50,
            focus_area='Songs',
            notes='Secret other notes'
        )
        # Attempt to read other user's session
        get_res = self.client.get(reverse('get_practice_session', kwargs={'session_id': other_session.id}))
        self.assertEqual(get_res.status_code, 404)

        # Attempt to update other user's session
        update_res = self.client.post(
            reverse('update_practice_session', kwargs={'session_id': other_session.id}),
            {'duration_minutes': 10, 'focus_area': 'Scales', 'notes': 'Hacked notes'},
            HTTP_X_REQUESTED_WITH='XMLHttpRequest'
        )
        self.assertEqual(update_res.status_code, 404)
        other_session.refresh_from_db()
        self.assertEqual(other_session.duration_minutes, 50)

        # Attempt to delete other user's session
        del_res = self.client.post(
            reverse('delete_practice_session', kwargs={'session_id': other_session.id}),
            HTTP_X_REQUESTED_WITH='XMLHttpRequest'
        )
        self.assertEqual(del_res.status_code, 404)
        self.assertTrue(PracticeSession.objects.filter(id=other_session.id).exists())

    def test_export_practice_csv(self):
        PracticeSession.objects.create(user=self.user, duration_minutes=35, focus_area='Chords', notes='CSV drill')
        response = self.client.get(reverse('export_practice_csv'))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response['Content-Type'], 'text/csv')
        self.assertIn(f'attachment; filename="fretmate_practice_{self.user.username}.csv"', response['Content-Disposition'])
        self.assertIn('CSV drill', response.content.decode('utf-8'))

    def test_guest_can_access_register_and_upgrade_account(self):
        self.client.logout()
        # Sign in as guest
        guest_res = self.client.post(reverse('guest_login'))
        self.assertEqual(guest_res.status_code, 302)
        guest_user = User.objects.get(username__startswith='guest_')

        # Create guest practice session and chord progress
        chord = Chord.objects.create(name='A Minor', genre='Pop', difficulty='Easy', diagram_data={'frets': [-1, 0, 2, 2, 1, 0]})
        PracticeSession.objects.create(user=guest_user, duration_minutes=20, focus_area='Chords', notes='Guest session')
        UserChordProgress.objects.create(user=guest_user, chord=chord, status='Learning')

        # Guest clicking "Register Free" must load the register page (200), not redirect to dashboard
        get_res = self.client.get(reverse('register'))
        self.assertEqual(get_res.status_code, 200)
        self.assertTemplateUsed(get_res, 'registration/register.html')
        self.assertTrue(get_res.context['is_guest'])

        # Submit registration to permanently save guest progress
        post_res = self.client.post(reverse('register'), {
            'username': 'upgradedguitarist',
            'email': 'alex@example.com',
            'role': UserProfile.ROLE_GUITARIST,
            'password1': 'StrongP@ssw0rd123!',
            'password2': 'StrongP@ssw0rd123!',
        })
        self.assertEqual(post_res.status_code, 302)
        new_user = User.objects.get(username='upgradedguitarist')
        # Guest account removed and progress migrated to new user
        self.assertFalse(User.objects.filter(id=guest_user.id).exists())
        self.assertTrue(PracticeSession.objects.filter(user=new_user, notes='Guest session').exists())
        self.assertTrue(UserChordProgress.objects.filter(user=new_user, chord=chord, status='Learning').exists())

    def test_regular_authenticated_user_redirected_from_register(self):
        response = self.client.get(reverse('register'))
        self.assertRedirects(response, reverse('dashboard'), fetch_redirect_response=False)

    def test_login_asks_role_first_and_enforces_role_match(self):
        self.client.logout()
        # Step 1: GET /login/ asks Student or Instructor first
        get_res = self.client.get(reverse('login'))
        self.assertEqual(get_res.status_code, 200)
        self.assertContains(get_res, 'chooseStudentBtn')
        self.assertContains(get_res, 'chooseInstructorBtn')
        self.assertContains(get_res, 'name="login_role"')

        # Setup a student and an instructor account
        self.user.profile.role = UserProfile.ROLE_GUITARIST
        self.user.profile.save()
        instructor = User.objects.create_user(username='teacher1', password='password')
        instructor.profile.role = UserProfile.ROLE_INSTRUCTOR
        instructor.profile.save()

        # Student trying to sign in via Instructor portal is rejected
        mismatch_student = self.client.post(reverse('login'), {
            'username': 'testuser',
            'password': 'password',
            'login_role': UserProfile.ROLE_INSTRUCTOR,
        })
        self.assertEqual(mismatch_student.status_code, 200)
        self.assertContains(mismatch_student, 'registered as a Student')

        # Instructor trying to sign in via Student portal is rejected
        mismatch_instructor = self.client.post(reverse('login'), {
            'username': 'teacher1',
            'password': 'password',
            'login_role': UserProfile.ROLE_GUITARIST,
        })
        self.assertEqual(mismatch_instructor.status_code, 200)
        self.assertContains(mismatch_instructor, 'registered as an Instructor')

        # Matching role sign-in succeeds for Student
        ok_student = self.client.post(reverse('login'), {
            'username': 'testuser',
            'password': 'password',
            'login_role': UserProfile.ROLE_GUITARIST,
        })
        self.assertEqual(ok_student.status_code, 302)

        # Matching role sign-in succeeds for Instructor
        self.client.logout()
        ok_instructor = self.client.post(reverse('login'), {
            'username': 'teacher1',
            'password': 'password',
            'login_role': UserProfile.ROLE_INSTRUCTOR,
        })
        self.assertEqual(ok_instructor.status_code, 302)


class PD3HardeningTests(TestCase):
    """Comprehensive PD3 Hardening tests for Practice Logger & Standard Features."""

    def setUp(self):
        self.guitarist = User.objects.create_user(
            username='hardened_guitarist',
            email='hardened_guitarist@fretmate.test',
            password='StrongPassword123!',
        )
        self.guitarist.profile.role = UserProfile.ROLE_GUITARIST
        self.guitarist.profile.save()

        self.other_guitarist = User.objects.create_user(
            username='other_guitarist',
            email='other_guitarist@fretmate.test',
            password='StrongPassword123!',
        )
        self.other_guitarist.profile.role = UserProfile.ROLE_GUITARIST
        self.other_guitarist.profile.save()

        self.instructor = User.objects.create_user(
            username='hardened_instructor',
            email='hardened_instructor@fretmate.test',
            password='StrongPassword123!',
        )
        self.instructor.profile.role = UserProfile.ROLE_INSTRUCTOR
        self.instructor.profile.save()

        self.client = Client()
        self.client.login(username='hardened_guitarist', password='StrongPassword123!')

    # --- 1. Core Feature Validation & Business Rules ---

    def test_core_logger_valid_input_ajax(self):
        res = self.client.post(
            reverse('logger'),
            {'duration_minutes': 45, 'focus_area': 'Scales', 'notes': 'C major scale boxes'},
            HTTP_X_REQUESTED_WITH='XMLHttpRequest',
        )
        self.assertEqual(res.status_code, 201)
        data = res.json()
        self.assertEqual(data['status'], 'success')
        self.assertEqual(data['session']['duration_minutes'], 45)
        self.assertTrue(
            PracticeSession.objects.filter(
                user=self.guitarist, duration_minutes=45, focus_area='Scales'
            ).exists()
        )

    def test_core_logger_non_ajax_post_redirects_prg(self):
        res = self.client.post(
            reverse('logger'),
            {'duration_minutes': 20, 'focus_area': 'Chords', 'notes': 'Standard POST PRG test'},
        )
        self.assertRedirects(res, reverse('logger'))
        self.assertTrue(PracticeSession.objects.filter(user=self.guitarist, notes='Standard POST PRG test').exists())

    def test_core_logger_invalid_duration_rejected(self):
        for bad_minutes in (0, -15, 601):
            res = self.client.post(
                reverse('logger'),
                {'duration_minutes': bad_minutes, 'focus_area': 'Chords', 'notes': 'Invalid duration'},
                HTTP_X_REQUESTED_WITH='XMLHttpRequest',
            )
            self.assertEqual(res.status_code, 400)
            data = res.json()
            self.assertEqual(data['status'], 'error')
            self.assertIn('duration_minutes', data['errors'])
        self.assertEqual(PracticeSession.objects.filter(user=self.guitarist).count(), 0)

    def test_core_logger_invalid_focus_area_and_long_notes_rejected(self):
        res = self.client.post(
            reverse('logger'),
            {'duration_minutes': 30, 'focus_area': 'InvalidCategory', 'notes': 'x' * 501},
            HTTP_X_REQUESTED_WITH='XMLHttpRequest',
        )
        self.assertEqual(res.status_code, 400)
        data = res.json()
        self.assertIn('focus_area', data['errors'])
        self.assertIn('notes', data['errors'])
        self.assertEqual(PracticeSession.objects.filter(user=self.guitarist).count(), 0)

    def test_core_logger_daily_limit_business_rule_enforced(self):
        # Log 2 sessions totaling 1200 minutes today (limit is 1440 minutes/day)
        PracticeSession.objects.create(user=self.guitarist, duration_minutes=600, focus_area='Chords')
        PracticeSession.objects.create(user=self.guitarist, duration_minutes=600, focus_area='Songs')

        # 241 more minutes exceeds 1440/day and must be rejected server-side
        over_res = self.client.post(
            reverse('logger'),
            {'duration_minutes': 241, 'focus_area': 'Rhythm', 'notes': 'Too much for one day'},
            HTTP_X_REQUESTED_WITH='XMLHttpRequest',
        )
        self.assertEqual(over_res.status_code, 400)
        self.assertIn('__all__', over_res.json()['errors'])
        self.assertEqual(PracticeSession.objects.filter(user=self.guitarist).count(), 2)

        # Exactly 240 more minutes brings total to 1440 and succeeds
        ok_res = self.client.post(
            reverse('logger'),
            {'duration_minutes': 240, 'focus_area': 'Rhythm', 'notes': 'Exactly daily cap'},
            HTTP_X_REQUESTED_WITH='XMLHttpRequest',
        )
        self.assertEqual(ok_res.status_code, 201)
        self.assertEqual(PracticeSession.objects.filter(user=self.guitarist).count(), 3)

    def test_core_update_invalid_input_rejected_and_data_preserved(self):
        session = PracticeSession.objects.create(
            user=self.guitarist, duration_minutes=30, focus_area='Chords', notes='Original notes'
        )
        res = self.client.post(
            reverse('update_practice_session', kwargs={'session_id': session.id}),
            {'duration_minutes': 0, 'focus_area': 'Chords', 'notes': 'Should not save'},
            HTTP_X_REQUESTED_WITH='XMLHttpRequest',
        )
        self.assertEqual(res.status_code, 400)
        self.assertIn('duration_minutes', res.json()['errors'])
        session.refresh_from_db()
        self.assertEqual(session.duration_minutes, 30)
        self.assertEqual(session.notes, 'Original notes')

    def test_invalid_session_id_returns_404(self):
        for route_name in ('get_practice_session', 'update_practice_session', 'delete_practice_session'):
            url = reverse(route_name, kwargs={'session_id': 999999})
            res = self.client.get(url) if route_name == 'get_practice_session' else self.client.post(url)
            self.assertEqual(res.status_code, 404)

    @override_settings(DEBUG=False, ALLOWED_HOSTS=['testserver', 'localhost', '127.0.0.1'])
    def test_custom_404_and_500_pages_rendered(self):
        res_404 = self.client.get('/this-route-does-not-exist-pd3/')
        self.assertEqual(res_404.status_code, 404)
        self.assertTemplateUsed(res_404, '404.html')
        self.assertContains(res_404, 'Off the Fretboard', status_code=404)

        req = HttpRequest()
        req.method = 'GET'
        res_500 = custom_500(req)
        self.assertEqual(res_500.status_code, 500)
        self.assertIn(b'Something Went Out of Tune', res_500.content)

    # --- 2. Security, Auth, RBAC, Isolation, POST-only, CSRF ---

    def test_core_feature_views_require_login(self):
        session = PracticeSession.objects.create(user=self.guitarist, duration_minutes=20, focus_area='Chords')
        self.client.logout()

        protected = [
            ('GET', reverse('logger')),
            ('POST', reverse('logger')),
            ('GET', reverse('get_practice_session', kwargs={'session_id': session.id})),
            ('POST', reverse('update_practice_session', kwargs={'session_id': session.id})),
            ('POST', reverse('delete_practice_session', kwargs={'session_id': session.id})),
            ('GET', reverse('export_practice_csv')),
            ('GET', reverse('profile')),
        ]
        for method, url in protected:
            res = self.client.get(url) if method == 'GET' else self.client.post(url, {})
            self.assertEqual(res.status_code, 302)
            self.assertIn(reverse('login'), res.url)

    def test_core_logger_routes_block_instructor_role(self):
        session = PracticeSession.objects.create(user=self.guitarist, duration_minutes=20, focus_area='Chords')
        self.client.logout()
        self.client.login(username='hardened_instructor', password='StrongPassword123!')

        # Page navigation redirects back to Instructor Dashboard
        res_page = self.client.get(reverse('logger'))
        self.assertRedirects(res_page, reverse('dashboard_instructor'))

        # AJAX access returns HTTP 403 Forbidden
        res_ajax = self.client.post(
            reverse('logger'),
            {'duration_minutes': 15, 'focus_area': 'Chords'},
            HTTP_X_REQUESTED_WITH='XMLHttpRequest',
        )
        self.assertEqual(res_ajax.status_code, 403)

        res_update = self.client.post(
            reverse('update_practice_session', kwargs={'session_id': session.id}),
            {'duration_minutes': 15, 'focus_area': 'Chords'},
            HTTP_X_REQUESTED_WITH='XMLHttpRequest',
        )
        self.assertEqual(res_update.status_code, 403)

    def test_cannot_access_or_modify_other_users_record(self):
        other_session = PracticeSession.objects.create(
            user=self.other_guitarist, duration_minutes=55, focus_area='Songs', notes='Private log'
        )
        self.assertEqual(
            self.client.get(reverse('get_practice_session', kwargs={'session_id': other_session.id})).status_code,
            404,
        )
        self.assertEqual(
            self.client.post(
                reverse('update_practice_session', kwargs={'session_id': other_session.id}),
                {'duration_minutes': 5, 'focus_area': 'Scales'},
                HTTP_X_REQUESTED_WITH='XMLHttpRequest',
            ).status_code,
            404,
        )
        self.assertEqual(
            self.client.post(
                reverse('delete_practice_session', kwargs={'session_id': other_session.id}),
                HTTP_X_REQUESTED_WITH='XMLHttpRequest',
            ).status_code,
            404,
        )
        other_session.refresh_from_db()
        self.assertEqual(other_session.duration_minutes, 55)

    def test_instructor_cannot_inspect_another_instructor_via_student_url(self):
        other_instructor = User.objects.create_user(username='other_teacher', password='StrongPassword123!')
        other_instructor.profile.role = UserProfile.ROLE_INSTRUCTOR
        other_instructor.profile.save()

        self.client.logout()
        self.client.login(username='hardened_instructor', password='StrongPassword123!')
        res = self.client.get(reverse('instructor_student_detail', kwargs={'student_id': other_instructor.id}))
        self.assertEqual(res.status_code, 404)

    def test_mutating_endpoints_reject_get_requests(self):
        session = PracticeSession.objects.create(user=self.guitarist, duration_minutes=20, focus_area='Chords')
        for url in (
            reverse('update_practice_session', kwargs={'session_id': session.id}),
            reverse('delete_practice_session', kwargs={'session_id': session.id}),
            reverse('logout'),
            reverse('guest_login'),
            reverse('api_chord_progress'),
        ):
            res = self.client.get(url)
            self.assertEqual(res.status_code, 405, f"GET unexpectedly succeeded on {url}")
        self.assertTrue(PracticeSession.objects.filter(id=session.id).exists())

    def test_csrf_enforced_on_post_forms(self):
        csrf_client = Client(enforce_csrf_checks=True)
        csrf_client.login(username='hardened_guitarist', password='StrongPassword123!')
        session = PracticeSession.objects.create(user=self.guitarist, duration_minutes=20, focus_area='Chords')

        for url in (
            reverse('logger'),
            reverse('update_practice_session', kwargs={'session_id': session.id}),
            reverse('delete_practice_session', kwargs={'session_id': session.id}),
            reverse('logout'),
        ):
            res = csrf_client.post(url, {'duration_minutes': 25, 'focus_area': 'Chords'})
            self.assertEqual(res.status_code, 403)

    def test_csv_export_sanitizes_formula_injection_and_isolates_user(self):
        PracticeSession.objects.create(
            user=self.guitarist, duration_minutes=15, focus_area='Chords', notes='=CMD("calc")'
        )
        PracticeSession.objects.create(
            user=self.other_guitarist, duration_minutes=99, focus_area='Songs', notes='OTHER_USER_SECRET'
        )
        res = self.client.get(reverse('export_practice_csv'))
        self.assertEqual(res.status_code, 200)
        body = res.content.decode('utf-8')
        self.assertIn("'=CMD(", body)
        self.assertNotIn('OTHER_USER_SECRET', body)

    def test_api_chord_progress_non_numeric_id_returns_400(self):
        res = self.client.post(
            reverse('api_chord_progress'),
            {'chord_id': 'not-an-integer', 'status': 'Learning'},
            content_type='application/json',
        )
        self.assertEqual(res.status_code, 400)

    # --- 3. Standard Features Validation & Data Integrity ---

    def test_profile_invalid_contact_and_goal_rejected(self):
        res = self.client.post(
            reverse('profile'),
            {
                'first_name': 'Brixel',
                'last_name': 'Dacumos',
                'email': 'hardened_guitarist@fretmate.test',
                'contact_number': 'invalid-phone-xyz',
                'weekly_goal_minutes': 5,
            },
        )
        self.assertEqual(res.status_code, 200)
        self.assertFormError(
            res.context['form'],
            'contact_number',
            'Enter a valid contact number (digits, +, -, spaces, or parentheses).',
        )
        self.assertTrue('weekly_goal_minutes' in res.context['form'].errors)

    def test_song_duplicate_and_non_youtube_url_rejected(self):
        Tab.objects.create(title='Test Track', artist='Test Band', genre='Rock', difficulty='Easy', key='G', content='G C D')
        res = self.client.post(
            reverse('songs'),
            {
                'title': 'test track',
                'artist': 'test band',
                'genre': 'Rock',
                'difficulty': 'Easy',
                'key': 'G',
                'youtube_url': 'https://evil.example.com/watch?v=12345678901',
                'content': 'G C D',
            },
        )
        self.assertEqual(res.status_code, 200)
        form = res.context['form']
        self.assertIn('youtube_url', form.errors)
        self.assertTrue(form.non_field_errors())

    def test_registration_blocks_reserved_guest_prefix(self):
        self.client.logout()
        res = self.client.post(
            reverse('register'),
            {
                'username': 'guest_fake123',
                'email': 'fakeguest@example.com',
                'role': UserProfile.ROLE_GUITARIST,
                'password1': 'StrongPassword123!',
                'password2': 'StrongPassword123!',
            },
        )
        self.assertEqual(res.status_code, 200)
        self.assertIn('username', res.context['form'].errors)

    def test_db_check_constraints_and_protect_fk_enforced(self):
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                PracticeSession.objects.create(user=self.guitarist, duration_minutes=0, focus_area='Chords')

        chord = Chord.objects.create(
            name='Cadd9 Hardened', genre='Acoustic', difficulty='Easy', diagram_data={'frets': [-1, 3, 2, 0, 3, 3]}
        )
        UserChordProgress.objects.create(user=self.guitarist, chord=chord, status='Mastered')
        with self.assertRaises(ProtectedError):
            with transaction.atomic():
                chord.delete()

    def test_guest_logout_post_and_cleanup_command_resolve_iss02(self):
        # 1. Logout via POST deletes temporary guest account immediately
        self.client.logout()
        self.client.post(reverse('guest_login'))
        guest_user = User.objects.get(username__startswith='guest_')
        logout_res = self.client.post(reverse('logout'))
        self.assertEqual(logout_res.status_code, 302)
        self.assertFalse(User.objects.filter(id=guest_user.id).exists())

        # 2. cleanup_guests deletes stale (>7 days) guests while preserving recent guests & regular users
        stale_guest = User.objects.create_user(username='guest_stale01')
        recent_guest = User.objects.create_user(username='guest_recent1')
        User.objects.filter(pk=stale_guest.pk).update(date_joined=timezone.now() - timedelta(days=10))

        call_command('cleanup_guests', days=7)
        self.assertFalse(User.objects.filter(pk=stale_guest.pk).exists())
        self.assertTrue(User.objects.filter(pk=recent_guest.pk).exists())
        self.assertTrue(User.objects.filter(pk=self.guitarist.pk).exists())

    def test_pd4_production_csrf_and_https_proxy_settings(self):
        from django.conf import settings
        self.assertTrue(any('onrender.com' in o for o in settings.CSRF_TRUSTED_ORIGINS))
        self.assertTrue(any('onrender.com' in h for h in settings.ALLOWED_HOSTS))
        self.assertEqual(settings.SECURE_PROXY_SSL_HEADER, ('HTTP_X_FORWARDED_PROTO', 'https'))
        self.assertIn('whitenoise.middleware.WhiteNoiseMiddleware', settings.MIDDLEWARE)
        self.assertEqual(settings.STATIC_URL, '/static/')

    def test_pd4_render_deployment_artifacts_exist(self):
        from django.conf import settings
        base = settings.BASE_DIR
        self.assertTrue((base / 'build.sh').exists())
        self.assertTrue((base / 'render.yaml').exists())
        self.assertTrue((base / '.python-version').exists())
        build_content = (base / 'build.sh').read_text(encoding='utf-8')
        self.assertIn('collectstatic', build_content)
        self.assertIn('migrate', build_content)
        render_content = (base / 'render.yaml').read_text(encoding='utf-8')
        self.assertIn('gunicorn fretmate_project.wsgi:application', render_content)

    def test_instructor_profile_hides_skill_level_and_practice_target(self):
        # Instructor should NOT see or edit Guitar Skill Level or Weekly Practice Target
        self.client.force_login(self.instructor)
        res = self.client.get(reverse('profile'))
        self.assertEqual(res.status_code, 200)
        self.assertNotContains(res, 'Guitar Skill Level')
        self.assertNotContains(res, 'Weekly Practice Target')
        self.assertNotIn('skill_level', res.context['form'].fields)
        self.assertNotIn('weekly_goal_minutes', res.context['form'].fields)

        orig_skill = self.instructor.profile.skill_level
        orig_goal = self.instructor.profile.weekly_goal_minutes
        post_res = self.client.post(reverse('profile'), {
            'first_name': 'Elena',
            'last_name': 'Updated',
            'email': self.instructor.email,
            'contact_number': '+63 912 345 6789',
            'bio': 'Updated instructor coaching bio',
            'skill_level': 'Beginner',
            'weekly_goal_minutes': '999',
        })
        self.assertEqual(post_res.status_code, 302)
        self.instructor.refresh_from_db()
        self.instructor.profile.refresh_from_db()
        self.assertEqual(self.instructor.last_name, 'Updated')
        self.assertEqual(self.instructor.profile.bio, 'Updated instructor coaching bio')
        self.assertEqual(self.instructor.profile.skill_level, orig_skill)
        self.assertEqual(self.instructor.profile.weekly_goal_minutes, orig_goal)

        # Guitarist MUST still see and edit Guitar Skill Level and Weekly Practice Target
        self.client.force_login(self.guitarist)
        g_res = self.client.get(reverse('profile'))
        self.assertEqual(g_res.status_code, 200)
        self.assertContains(g_res, 'Guitar Skill Level')
        self.assertContains(g_res, 'Weekly Practice Target')
        self.assertIn('skill_level', g_res.context['form'].fields)
        self.assertIn('weekly_goal_minutes', g_res.context['form'].fields)

    def test_landing_page_telemetry_and_library_chord_explorer(self):
        self.client.logout()
        res = self.client.get(reverse('home'))
        self.assertEqual(res.status_code, 200)
        self.assertIn('chord_count', res.context)
        self.assertIn('song_count', res.context)
        self.assertIn('total_practice_minutes', res.context)
        self.assertIn('active_musicians', res.context)
        self.assertContains(res, 'Chord Library')
        self.assertContains(res, '16-Fret Chord Explorer')
        self.assertNotContains(res, 'Try FretMate Live')
        self.assertNotContains(res, 'id="horizontalFretboardSvg"')

        # 16-Fret Guitar Chords Explorer lives inside authenticated Chord Library (/library/)
        self.client.force_login(self.guitarist)
        lib_res = self.client.get(reverse('library'))
        self.assertEqual(lib_res.status_code, 200)
        self.assertContains(lib_res, 'id="tabBtnChordExplorer"')
        self.assertContains(lib_res, 'id="horizontalFretboardSvg"')
        self.assertContains(lib_res, 'id="rootNoteMatrix"')
        self.assertContains(lib_res, 'id="chordTypeMatrix"')
        self.assertContains(lib_res, 'id="explorerDiagramsView"')





