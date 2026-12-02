from datetime import timedelta

from django.db import IntegrityError, transaction
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from accounts.models import CustomUser
from .models import Certificate, Event, Participant, Registration


def make_user(username, role):
    return CustomUser.objects.create_user(
        username=username, email=f'{username}@example.com', password='Test1234$', role=role)


class CertificateBaseTest(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.officer = make_user('officer1', CustomUser.Role.ADMIN)
        cls.coord = make_user('coord1', CustomUser.Role.COORDINATOR)
        cls.coord2 = make_user('coord2', CustomUser.Role.COORDINATOR)
        cls.adviser = make_user('adviser1', CustomUser.Role.ADVISER)
        cls.event = Event.objects.create(
            name='Workshop', event_date=timezone.localdate() - timedelta(days=1),
            venue='Room 1', coordinator=cls.coord, created_by=cls.officer)
        cls.participant = Participant.objects.create(
            first_name='Ana', last_name='Cruz', email='ana@example.com',
            participant_type='STUDENT', student_id='23-0001', created_by=cls.officer)
        cls.reg = Registration.objects.create(
            event=cls.event, participant=cls.participant, attended=True, registered_by=cls.officer)

    def issue_url(self, reg=None):
        return reverse('issue_certificate', args=[(reg or self.reg).pk])


class IssuanceTests(CertificateBaseTest):
    def test_issue_certificate_valid(self):
        self.client.force_login(self.officer)
        response = self.client.post(self.issue_url())
        cert = Certificate.objects.get(registration=self.reg)
        self.assertRedirects(response, reverse('certificate_detail', args=[cert.pk]))
        self.assertTrue(cert.certificate_number.startswith('VC-'))
        self.assertEqual(cert.issued_by, self.officer)

    def test_issue_blocked_when_not_attended(self):
        other = Participant.objects.create(
            first_name='Ben', last_name='Lee', email='ben@example.com',
            participant_type='GUEST', created_by=self.officer)
        reg = Registration.objects.create(
            event=self.event, participant=other, attended=False, registered_by=self.officer)
        self.client.force_login(self.officer)
        response = self.client.post(self.issue_url(reg), follow=True)
        self.assertFalse(Certificate.objects.filter(registration=reg).exists())
        self.assertContains(response, 'not eligible')

    def test_duplicate_certificate_blocked_by_view(self):
        self.client.force_login(self.officer)
        self.client.post(self.issue_url())
        response = self.client.post(self.issue_url(), follow=True)
        self.assertEqual(Certificate.objects.filter(registration=self.reg).count(), 1)
        self.assertContains(response, 'Duplicate blocked')

    def test_duplicate_certificate_blocked_by_database(self):
        Certificate.objects.create(registration=self.reg, issued_by=self.officer)
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Certificate.objects.create(registration=self.reg, issued_by=self.officer)
        self.assertEqual(Certificate.objects.count(), 1)

    def test_cannot_issue_before_event_date(self):
        future = Event.objects.create(
            name='Future', event_date=timezone.localdate() + timedelta(days=5),
            venue='Hall', coordinator=self.coord, created_by=self.officer)
        reg = Registration.objects.create(
            event=future, participant=self.participant, attended=True, registered_by=self.officer)
        self.client.force_login(self.officer)
        self.client.post(self.issue_url(reg))
        self.assertFalse(Certificate.objects.filter(registration=reg).exists())

    def test_claimed_certificate_cannot_be_voided(self):
        cert = Certificate.objects.create(
            registration=self.reg, issued_by=self.officer, claim_status='CLAIMED')
        self.client.force_login(self.officer)
        self.client.post(reverse('certificate_delete', args=[cert.pk]))
        self.assertTrue(Certificate.objects.filter(pk=cert.pk).exists())


class ValidationTests(CertificateBaseTest):
    def test_create_event_valid(self):
        self.client.force_login(self.officer)
        response = self.client.post(reverse('event_create'), {
            'name': 'New Event', 'event_date': timezone.localdate().isoformat(),
            'venue': 'Hall', 'description': '', 'coordinator': self.coord.pk})
        self.assertRedirects(response, reverse('event_list'))
        self.assertTrue(Event.objects.filter(name='New Event').exists())

    def test_create_event_invalid(self):
        self.client.force_login(self.officer)
        response = self.client.post(reverse('event_create'), {
            'name': '', 'event_date': '2099-01-01', 'venue': '', 'description': ''})
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.context['form'].errors)
        self.assertEqual(Event.objects.count(), 1)

    def test_student_without_student_id_rejected(self):
        self.client.force_login(self.officer)
        response = self.client.post(reverse('participant_create'), {
            'first_name': 'Cara', 'last_name': 'Diaz', 'email': 'cara@example.com',
            'participant_type': 'STUDENT', 'student_id': ''})
        self.assertEqual(response.status_code, 200)
        self.assertFalse(Participant.objects.filter(email='cara@example.com').exists())


class AccessControlTests(CertificateBaseTest):
    def test_certificate_list_requires_login(self):
        url = reverse('certificate_list')
        response = self.client.get(url)
        self.assertRedirects(response, f"{reverse('login')}?next={url}")

    def test_issue_requires_login(self):
        response = self.client.post(self.issue_url())
        self.assertEqual(response.status_code, 302)
        self.assertFalse(Certificate.objects.exists())

    def test_coordinator_cannot_open_certificate_list(self):
        self.client.force_login(self.coord)
        self.assertEqual(self.client.get(reverse('certificate_list')).status_code, 403)

    def test_adviser_cannot_issue_certificate(self):
        self.client.force_login(self.adviser)
        response = self.client.post(self.issue_url())
        self.assertEqual(response.status_code, 403)
        self.assertFalse(Certificate.objects.exists())

    def test_coordinator_cannot_view_other_coordinators_event(self):
        self.client.force_login(self.coord2)
        response = self.client.get(reverse('event_detail', args=[self.event.pk]))
        self.assertEqual(response.status_code, 404)

    def test_coordinator_cannot_mark_attendance_on_other_event(self):
        self.client.force_login(self.coord2)
        response = self.client.post(reverse('toggle_attendance', args=[self.reg.pk]))
        self.assertEqual(response.status_code, 403)
        self.reg.refresh_from_db()
        self.assertTrue(self.reg.attended)


class RobustnessTests(CertificateBaseTest):
    def test_unknown_ids_return_404(self):
        self.client.force_login(self.officer)
        self.assertEqual(self.client.get(reverse('event_detail', args=[99999])).status_code, 404)
        self.assertEqual(self.client.get(reverse('certificate_detail', args=[99999])).status_code, 404)
        self.assertEqual(self.client.post(reverse('issue_certificate', args=[99999])).status_code, 404)

    def test_bad_filter_values_do_not_crash(self):
        self.client.force_login(self.officer)
        self.assertEqual(self.client.get(reverse('certificate_issue') + '?event=abc').status_code, 200)
        self.assertEqual(
            self.client.get(reverse('certificate_list') + '?event=abc&status=zzz').status_code, 200)