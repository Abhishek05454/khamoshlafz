from django.contrib.auth import authenticate, login, logout, update_session_auth_hash
from django.middleware.csrf import get_token
from django.utils.decorators import method_decorator
from django.views.decorators.csrf import csrf_protect, ensure_csrf_cookie
from rest_framework import status
from rest_framework.authentication import SessionAuthentication
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from .serializers import (
	PasswordChangeSerializer,
	ProfileSerializer,
	RegistrationSerializer,
	UserSummarySerializer,
)


class CsrfTokenView(APIView):
	authentication_classes = ()
	permission_classes = (AllowAny,)

	@method_decorator(ensure_csrf_cookie)
	def get(self, request):
		return Response({"csrf_token": get_token(request._request)})


@method_decorator(csrf_protect, name="dispatch")
class RegistrationView(APIView):
	authentication_classes = (SessionAuthentication,)
	permission_classes = (AllowAny,)
	throttle_classes = (ScopedRateThrottle,)
	throttle_scope = "auth_register"

	def post(self, request):
		serializer = RegistrationSerializer(data=request.data)
		serializer.is_valid(raise_exception=True)
		user = serializer.save()
		return Response(UserSummarySerializer(user).data, status=status.HTTP_201_CREATED)


@method_decorator(csrf_protect, name="dispatch")
class LoginView(APIView):
	authentication_classes = (SessionAuthentication,)
	permission_classes = (AllowAny,)
	throttle_classes = (ScopedRateThrottle,)
	throttle_scope = "auth_login"

	def post(self, request):
		username = request.data.get("username")
		password = request.data.get("password")
		if not isinstance(username, str) or not isinstance(password, str):
			return Response(
				{"detail": "Username and password are required."},
				status=status.HTTP_400_BAD_REQUEST,
			)

		user = authenticate(request=request._request, username=username, password=password)
		if user is None:
			return Response(
				{"detail": "Invalid username or password."},
				status=status.HTTP_400_BAD_REQUEST,
			)

		login(request._request, user)
		return Response(
			{
				"user": UserSummarySerializer(user).data,
				"csrf_token": get_token(request._request),
			}
		)


@method_decorator(csrf_protect, name="dispatch")
class LogoutView(APIView):
	authentication_classes = (SessionAuthentication,)
	permission_classes = (IsAuthenticated,)

	def post(self, request):
		logout(request._request)
		return Response(status=status.HTTP_204_NO_CONTENT)


class ProfileView(APIView):
	authentication_classes = (SessionAuthentication,)
	permission_classes = (IsAuthenticated,)

	def get(self, request):
		return Response(UserSummarySerializer(request.user).data)

	def patch(self, request):
		serializer = ProfileSerializer(request.user, data=request.data, partial=True)
		serializer.is_valid(raise_exception=True)
		serializer.save()
		return Response(serializer.data)


@method_decorator(csrf_protect, name="dispatch")
class PasswordChangeView(APIView):
	authentication_classes = (SessionAuthentication,)
	permission_classes = (IsAuthenticated,)

	def post(self, request):
		serializer = PasswordChangeSerializer(data=request.data, context={"request": request})
		serializer.is_valid(raise_exception=True)
		request.user.set_password(serializer.validated_data["new_password"])
		request.user.save(update_fields=("password",))
		update_session_auth_hash(request._request, request.user)
		return Response({"detail": "Password changed successfully."})
