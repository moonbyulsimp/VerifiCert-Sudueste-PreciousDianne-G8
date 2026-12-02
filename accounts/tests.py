from django.test import TestCase
from django.urls import reverse

from .models import CustomUser


class AccountSecurityTests(TestCase):
    def test_registration_ignores_submitted_role(self):
        self.client.post(reverse('register'), {
            'first_name': 'Test', 'last_name': 'User', 'username': 'newuser',
            'email': 'newuser@example.com', 'password1': 'Str0ng!Pass#2026',
            'password2': 'Str0ng!Pass#2026', 'role': 'ADMIN'})
        user = CustomUser.objects.get(username='newuser')
        self.assertEqual(user.role, CustomUser.Role.COORDINATOR)

    def test_profile_cannot_change_role(self):
        user = CustomUser.objects.create_user(
            username='coord', email='coord@example.com', password='Test1234$',
            role=CustomUser.Role.COORDINATOR)
        self.client.force_login(user)
        self.client.post(reverse('profile_edit'), {
            'first_name': 'A', 'last_name': 'B', 'email': 'coord@example.com',
            'contact_number': '', 'role': 'ADMIN'})
        user.refresh_from_db()
        self.assertEqual(user.role, CustomUser.Role.COORDINATOR)