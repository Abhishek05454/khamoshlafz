# Authentication API

## Strategy

The API uses Django session authentication. The browser stores only Django's `sessionid` cookie, which is HttpOnly, SameSite=Lax, and Secure whenever `DEBUG=False`. Authentication state and session tokens must not be copied into localStorage or exposed in API response bodies. Django's default password hasher and configured password validators are used.

The intended browser integration is a same-origin Next.js server-side proxy/rewrite to Django. The proxy must forward the browser's `Cookie`, `Origin`, and `X-CSRFToken` request headers as appropriate, and pass Django's `Set-Cookie` response headers back to the browser. Configure `CSRF_TRUSTED_ORIGINS` with the exact browser origin in deployments where the forwarded `Origin` differs from Django's request host. Do not allow arbitrary origins.

## CSRF flow

1. Request `GET /api/auth/csrf/` and keep the returned `csrf_token` in memory.
2. Send that token in the `X-CSRFToken` header for registration, login, logout, profile updates, and password changes. Send cookies with same-origin requests.
3. Login rotates the CSRF token and returns the fresh token in the response body. The CSRF cookie itself is HttpOnly.

## Endpoints

- `GET /api/auth/csrf/`: issue a CSRF cookie and token.
- `POST /api/auth/register/`: create an account. Body: `username`, `password`; optional `email`, `first_name`, `last_name`.
- `POST /api/auth/login/`: establish a session. Body: `username`, `password`.
- `POST /api/auth/logout/`: end the current session.
- `GET /api/auth/me/`: retrieve the current user's safe profile fields.
- `PATCH /api/auth/me/`: update the current user's `email`, `first_name`, `last_name`, or `profile_image`. Username and account privilege fields are read-only.
- `POST /api/auth/password/`: change password. Body: `old_password`, `new_password`.

User responses contain only `id`, `username`, `email`, `first_name`, `last_name`, and `profile_image`; password hashes and privilege fields are not serialized. Login and registration have scoped anonymous throttles. Production deployments should configure a shared cache backend so throttles work consistently across application workers.
