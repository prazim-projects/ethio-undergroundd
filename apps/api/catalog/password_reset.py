"""Email-based password recovery for the web and native clients."""
import json
import logging
from urllib.parse import urlencode

from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import PasswordResetForm, SetPasswordForm
from django.contrib.auth.tokens import default_token_generator
from django.core.cache import cache
from django.core.mail import send_mail
from django.db import transaction
from django.http import JsonResponse
from django.utils.crypto import salted_hmac
from django.utils.encoding import force_bytes
from django.utils.http import urlsafe_base64_decode, urlsafe_base64_encode
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.debug import sensitive_post_parameters
from rest_framework.authtoken.models import Token

logger = logging.getLogger(__name__)
RESET_MESSAGE = "If an eligible account uses that email, a password reset link will be sent."
INVALID_LINK = "This password reset link is invalid or has expired. Request a new link."


def _payload(request):
    try:
        data = json.loads(request.body)
    except (ValueError, UnicodeDecodeError):
        return None
    return data if isinstance(data, dict) else None


def _limited(request, operation, limit):
    # Use the direct peer address, never a caller-supplied forwarding header.
    key = "password-reset:" + salted_hmac(operation, request.META.get("REMOTE_ADDR", "")).hexdigest()
    if cache.add(key, 1, timeout=600):
        return False
    try:
        return cache.incr(key) > limit
    except ValueError:  # The window expired between add and incr.
        cache.add(key, 1, timeout=600)
        return False


def _too_many():
    response = JsonResponse({"error": "Too many attempts. Please try again in 10 minutes."}, status=429)
    response["Retry-After"] = "600"
    return response


@csrf_exempt
@never_cache
def forgot_password(request):
    if request.method != "POST":
        return JsonResponse({"error": "POST required"}, status=405)
    if _limited(request, "forgot", 5):
        return _too_many()
    data = _payload(request)
    if data is None or not isinstance(data.get("email"), str):
        return JsonResponse({"error": "A valid email address is required"}, status=400)
    form = PasswordResetForm({"email": data["email"].strip()})
    if not form.is_valid():
        return JsonResponse({"error": "A valid email address is required"}, status=400)
    email = form.cleaned_data["email"]
    # Suppress duplicate emails across IP addresses without revealing eligibility.
    key = "password-reset-email:" + salted_hmac("email", email.casefold()).hexdigest()
    if cache.add(key, True, timeout=60):
        for user in form.get_users(email):  # Active accounts with a usable password only.
            fragment = urlencode({
                "uid": urlsafe_base64_encode(force_bytes(user.pk)),
                "token": default_token_generator.make_token(user),
            })
            # A fragment keeps credentials out of HTTP access logs and referrers.
            url = f"{settings.FRONTEND_URL}/reset-password#{fragment}"
            minutes = max(1, settings.PASSWORD_RESET_TIMEOUT // 60)
            body = (
                "A password reset was requested for your Ethio Underground account.\n\n"
                f"Choose a new password using this link:\n{url}\n\n"
                f"This link expires in {minutes} minutes and can only be used once.\n"
                "If you did not request this, ignore this email. Your password has not changed.\n"
            )
            try:
                send_mail("Reset your Ethio Underground password", body, settings.DEFAULT_FROM_EMAIL, [user.email])
            except Exception as error:
                # Never expose account existence or email/token content on delivery failure.
                logger.error("Password reset email delivery failed (%s).", type(error).__name__)
    return JsonResponse({"message": RESET_MESSAGE})


@csrf_exempt
@never_cache
@sensitive_post_parameters("password", "confirmPassword", "token")
def reset_password(request):
    if request.method != "POST":
        return JsonResponse({"error": "POST required"}, status=405)
    if _limited(request, "confirm", 20):
        return _too_many()
    data = _payload(request)
    if data is None:
        return JsonResponse({"error": "JSON object required"}, status=400)
    uid, token = data.get("uid"), data.get("token")
    if not isinstance(uid, str) or not isinstance(token, str) or len(uid) > 128 or len(token) > 128:
        return JsonResponse({"error": INVALID_LINK}, status=400)
    try:
        user_id = urlsafe_base64_decode(uid).decode()
        # Lock across verification and password change so a link cannot be reused concurrently.
        with transaction.atomic():
            user = get_user_model().objects.select_for_update().get(pk=user_id, is_active=True)
            if not user.has_usable_password() or not default_token_generator.check_token(user, token):
                return JsonResponse({"error": INVALID_LINK}, status=400)
            password, confirmation = data.get("password"), data.get("confirmPassword")
            if not isinstance(password, str) or not isinstance(confirmation, str):
                return JsonResponse({"error": "Password and confirmation are required"}, status=400)
            form = SetPasswordForm(user, {"new_password1": password, "new_password2": confirmation})
            if not form.is_valid():
                return JsonResponse({"error": " ".join(message for errors in form.errors.values() for message in errors)}, status=400)
            form.save()
            # Django sessions invalidate via the password hash; API tokens need explicit revocation.
            Token.objects.filter(user=user).delete()
    except (ValueError, TypeError, OverflowError, UnicodeDecodeError, get_user_model().DoesNotExist):
        return JsonResponse({"error": INVALID_LINK}, status=400)
    return JsonResponse({"message": "Your password has been reset. Sign in with your new password."})
