from django.test import TestCase

# Create your tests here.
from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from rest_framework.test import APIClient

User = get_user_model()
TEST_PASSWORD = "A-very-Strong-Passphrase-984!"
NEW_TEST_PASSWORD = "Another-Strong-Passphrase-472!"


@override_settings(
	REST_FRAMEWORK={
		"DEFAULT_AUTHENTICATION_CLASSES": [
			"rest_framework.authentication.SessionAuthentication",
		],
		"DEFAULT_PERMISSION_CLASSES": [
			"rest_framework.permissions.IsAuthenticated",
		],
		"DEFAULT_THROTTLE_RATES": {
			"auth_login": "1000/minute",
			"auth_register": "1000/hour",
		},
	}
)
class AuthenticationApiTests(TestCase):
	def setUp(self):
		self.client = APIClient(enforce_csrf_checks=True)

	def csrf_token(self):
		response = self.client.get("/api/auth/csrf/")
		self.assertEqual(response.status_code, 200)
		self.assertIn("csrf_token", response.data)
		self.assertIn("csrftoken", response.cookies)
		return response.data["csrf_token"]

	def post_with_csrf(self, path, data):
		return self.client.post(
			path,
			data,
			format="json",
			HTTP_X_CSRFTOKEN=self.csrf_token(),
		)

	def create_user(self, username="reader", password=TEST_PASSWORD):
		return User.objects.create_user(username=username, password=password)

	def login_user(self, username="reader", password=TEST_PASSWORD):
		response = self.post_with_csrf(
			"/api/auth/login/",
			{"username": username, "password": password},
		)
		self.assertEqual(response.status_code, 200)
		return response

	def test_registration_hashes_password_and_returns_safe_user_data(self):
		response = self.post_with_csrf(
			"/api/auth/register/",
			{
				"username": "new-reader",
				"email": "reader@example.test",
				"first_name": "New",
				"last_name": "Reader",
				"password": TEST_PASSWORD,
			},
		)

		self.assertEqual(response.status_code, 201)
		user = User.objects.get(username="new-reader")
		self.assertTrue(user.check_password(TEST_PASSWORD))
		self.assertNotEqual(user.password, TEST_PASSWORD)
		self.assertNotIn("password", response.data)
		self.assertNotIn("is_superuser", response.data)
		self.assertNotIn("is_staff", response.data)

	def test_registration_requires_csrf_and_valid_password(self):
		response = self.client.post(
			"/api/auth/register/",
			{"username": "no-csrf", "password": TEST_PASSWORD},
			format="json",
		)
		self.assertEqual(response.status_code, 403)

		response = self.post_with_csrf(
			"/api/auth/register/",
			{"username": "weak-password", "password": "password"},
		)
		self.assertEqual(response.status_code, 400)
		self.assertIn("password", response.data)

	def test_registration_rejects_duplicate_username(self):
		self.create_user()
		response = self.post_with_csrf(
			"/api/auth/register/",
			{"username": "reader", "password": TEST_PASSWORD},
		)
		self.assertEqual(response.status_code, 400)
		self.assertIn("username", response.data)

	def test_login_rejects_invalid_credentials_and_requires_csrf(self):
		self.create_user()
		response = self.client.post(
			"/api/auth/login/",
			{"username": "reader", "password": "incorrect"},
			format="json",
		)
		self.assertEqual(response.status_code, 403)

		response = self.post_with_csrf(
			"/api/auth/login/",
			{"username": "reader", "password": "incorrect"},
		)
		self.assertEqual(response.status_code, 400)
		self.assertEqual(response.data["detail"], "Invalid username or password.")

	def test_login_sets_http_only_session_and_does_not_return_password(self):
		self.create_user()
		response = self.login_user()

		self.assertIn("sessionid", response.cookies)
		self.assertTrue(response.cookies["sessionid"]["httponly"])
		self.assertEqual(response.cookies["sessionid"]["samesite"], "Lax")
		self.assertIn("csrf_token", response.data)
		self.assertNotIn("password", response.data["user"])

	def test_logout_requires_authentication_and_csrf_then_clears_session(self):
		response = self.client.post("/api/auth/logout/", {}, format="json")
		self.assertEqual(response.status_code, 403)

		self.create_user()
		self.login_user()
		response = self.client.post("/api/auth/logout/", {}, format="json")
		self.assertEqual(response.status_code, 403)

		response = self.client.post(
			"/api/auth/logout/",
			{},
			format="json",
			HTTP_X_CSRFTOKEN=self.csrf_token(),
		)
		self.assertEqual(response.status_code, 204)
		profile_response = self.client.get("/api/auth/me/")
		self.assertIn(profile_response.status_code, (401, 403))

	def test_profile_requires_authentication_and_updates_only_current_user(self):
		owner = self.create_user(username="owner")
		other = self.create_user(username="other")

		response = self.client.get("/api/auth/me/")
		self.assertIn(response.status_code, (401, 403))

		self.login_user(username="owner")
		response = self.client.patch(
			"/api/auth/me/",
			{"first_name": "Updated", "username": "other"},
			format="json",
			HTTP_X_CSRFTOKEN=self.csrf_token(),
		)
		self.assertEqual(response.status_code, 200)
		owner.refresh_from_db()
		other.refresh_from_db()
		self.assertEqual(owner.first_name, "Updated")
		self.assertEqual(owner.username, "owner")
		self.assertEqual(other.first_name, "")
		self.assertNotIn("password", response.data)

	def test_password_change_validates_old_and_new_password_and_keeps_session(self):
		user = self.create_user()
		self.login_user()

		wrong_old = self.client.post(
			"/api/auth/password/",
			{"old_password": "wrong", "new_password": NEW_TEST_PASSWORD},
			format="json",
			HTTP_X_CSRFTOKEN=self.csrf_token(),
		)
		self.assertEqual(wrong_old.status_code, 400)

		weak_new = self.client.post(
			"/api/auth/password/",
			{"old_password": TEST_PASSWORD, "new_password": "password"},
			format="json",
			HTTP_X_CSRFTOKEN=self.csrf_token(),
		)
		self.assertEqual(weak_new.status_code, 400)

		changed = self.client.post(
			"/api/auth/password/",
			{"old_password": TEST_PASSWORD, "new_password": NEW_TEST_PASSWORD},
			format="json",
			HTTP_X_CSRFTOKEN=self.csrf_token(),
		)
		self.assertEqual(changed.status_code, 200)
		user.refresh_from_db()
		self.assertTrue(user.check_password(NEW_TEST_PASSWORD))
		self.assertEqual(self.client.get("/api/auth/me/").status_code, 200)
