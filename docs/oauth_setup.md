# OAuth Setup — Google & Facebook Login

JobFusion supports "Continue with Google" / "Continue with Facebook" login via
`django-allauth`. The buttons only appear on the login/register pages once real
credentials are configured — until then, they're hidden and password-based
login/registration works exactly as before (verified directly: an unconfigured
provider would otherwise raise `SocialApp.DoesNotExist` and 500 the whole
login page, so the templates check for a configured `SocialApp` per provider
before rendering anything).

Google/Facebook sign-up always creates a **job seeker** account
(`accounts/adapters.py::SocialAccountAdapter`) — allauth's auto-signup flow
has no step to ask "job seeker or employer?", so employers should still use
the password-based registration form, which captures the company details a
`Company` record needs.

## 1. Google OAuth

1. Go to <https://console.cloud.google.com/>.
2. Create a project (e.g. "JobFusion").
3. APIs & Services → Enable "Google+ API" and "People API".
4. APIs & Services → Credentials → Create Credentials → OAuth 2.0 Client ID.
   - Application type: **Web application**
   - Authorized redirect URIs:
     - `http://localhost:8001/auth/google/login/callback/`
     - `http://127.0.0.1:8001/auth/google/login/callback/`
     - (add your real production domain's equivalent when deploying)
5. Copy the **Client ID** and **Client Secret**.

## 2. Facebook OAuth

1. Go to <https://developers.facebook.com/apps/>.
2. Create App → type "Consumer".
3. Add the **Facebook Login** product.
4. Facebook Login → Settings → Valid OAuth Redirect URIs:
   - `http://localhost:8001/auth/facebook/login/callback/`
5. Settings → Basic → copy the **App ID** and **App Secret**.

## 3. Register the credentials in Django admin

1. Log in to `/admin/` as a superuser.
2. Go to **Sites** → confirm/edit the one row (id=1) to match your real
   domain (it defaults to `example.com` after first migration — harmless for
   local dev, but update it before deploying).
3. Go to **Social applications** → **Add social application**:
   - Provider: Google (repeat for Facebook)
   - Name: anything descriptive, e.g. "Google"
   - Client id / Secret key: paste from steps above
   - Sites: add the one Site row from step 2
   - Save.
4. Refresh the login/register page — the corresponding "Continue with ..."
   button now appears automatically (no code change, no restart needed).

## Notes

- `django-allauth` is mounted at `/auth/`, not `/accounts/` — our own
  `accounts` app already owns `/accounts/login/`, `/accounts/register/`, etc.
  Only the provider-specific OAuth entry points
  (`/auth/google/login/`, `/auth/facebook/login/callback/`, ...) are actually
  used; allauth's own generic login/logout/signup views at that prefix are
  unused.
- `ACCOUNT_EMAIL_VERIFICATION` / `SOCIALACCOUNT_EMAIL_VERIFICATION` are both
  `"none"`, matching this project's system-wide removal of email
  verification (M10) — a social login is auto-verified and auto-logged-in the
  same way password registration is.
- A successful social login redirects to the same place a password login
  does (`LOGIN_REDIRECT_URL` → `accounts:redirect_after_login` →
  `dashboard:home`) — no separate redirect setting was introduced for this.
