from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from .models import User


class AccountAuthenticationTests(APITestCase):
    def test_student_registration_returns_jwt_tokens(self):
        response = self.client.post(
            reverse("api-register"),
            {
                "email": "student@example.com",
                "first_name": "Asha",
                "last_name": "Nair",
                "password": "StrongPassphrase!2040",
                "role": User.Role.ADMIN,
            },
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data["user"]["role"], User.Role.STUDENT)
        self.assertTrue(response.data["access"])
        self.assertTrue(response.data["refresh"])
        user = User.objects.get(email="student@example.com")
        self.assertTrue(user.check_password("StrongPassphrase!2040"))

    def test_registration_rejects_weak_password(self):
        response = self.client.post(
            reverse("api-register"),
            {
                "email": "student@example.com",
                "password": "password",
            },
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(User.objects.filter(email="student@example.com").exists())

    def test_login_uses_email_and_returns_jwt_tokens(self):
        User.objects.create_user(
            email="student@example.com",
            password="StrongPassphrase!2040",
        )

        response = self.client.post(
            reverse("token_obtain_pair"),
            {
                "email": "student@example.com",
                "password": "StrongPassphrase!2040",
            },
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertTrue(response.data["access"])
        self.assertTrue(response.data["refresh"])
