import json
import io
import logging
import os
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from pathlib import Path
from PIL import Image
import secrets
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET

from django.conf import settings
from django.contrib import messages
from django.contrib.auth import get_user_model, login
from django.contrib.auth.hashers import check_password, make_password
from django.contrib.auth.decorators import login_required, user_passes_test
from django.contrib.auth.views import LoginView, LogoutView
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Q
from django.http import FileResponse, Http404, HttpResponse, HttpResponseBadRequest, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils.html import escape
from django.utils import timezone
from django.views.decorators.cache import cache_control
from django.views.decorators.http import require_GET, require_POST

from .forms import (
    CommentForm,
    EmailPreferencesForm,
    EmailOTPCodeForm,
    FeatureSuggestionForm,
    ForgotPasswordForm,
    HelpTicketForm,
    IssueForm,
    ModrinthReleaseForm,
    ModrinthReleaseEditForm,
    IssueEditForm,
    NewsPostForm,
    PollOptionForm,
    PasswordResetOTPForm,
    PollForm,
    PollTitleForm,
    ProfileForm,
    SignupForm,
    SuggestionTitleForm,
    WikiEditForm,
)
from .models import (
    Attachment,
    Comment,
    CommentAttachment,
    CommunityNotification,
    CurseForgeFeaturedRelease,
    EmailOTP,
    FeaturePoll,
    FeatureSuggestion,
    HelpComment,
    HelpTicket,
    Issue,
    IssueAlias,
    MOD_LOADER_PREFIXES,
    NewsAttachment,
    NewsComment,
    NewsPost,
    ReleaseSiteSettings,
    PollOption,
    PollOptionAttachment,
    PollComment,
    PollVote,
    SiteState,
    SuggestionAttachment,
    SuggestionComment,
    SuggestionCommentAttachment,
    TicketSequence,
    WikiPage,
    UserProfile,
)
from .templatetags.markdown_extras import markdown as render_markdown
from .wiki_guides import GUIDE_DESCRIPTIONS, LEGACY_WIKI_SLUGS
from .curseforge import (
    find_release_file_ids,
    get_file_download_url as get_curseforge_file_download_url,
    get_releases as get_curseforge_releases,
    get_release_changelog as get_curseforge_release_changelog,
    is_configured as curseforge_is_configured,
    publish_release as publish_curseforge_release,
    update_release_file as update_curseforge_release_file,
)
from .modrinth import get_releases, publish_release, release_choices, update_release as update_modrinth_release

logger = logging.getLogger(__name__)

ALLOWED_FILE_TYPES = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".txt", ".log", ".zip"}
MAX_FILE_BYTES = 10 * 1024 * 1024
MAX_MARKDOWN_IMAGE_BYTES = 1024 * 1024
MAX_FILE_COUNT = 5
SITEMAP_NAMESPACE = "http://www.sitemaps.org/schemas/sitemap/0.9"


OTP_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"

def issue_email_otp(email: str, purpose: str, user=None):
    """Create and email a new hashed OTP, returning (sent, wait, challenge)."""
    email = email.strip().lower()
    now = timezone.now()
    challenge_scope = EmailOTP.objects.filter(email__iexact=email, purpose=purpose, user=user)
    with transaction.atomic():
        latest = challenge_scope.select_for_update().order_by("-created_at").first()
        if latest:
            wait = latest.cooldown_remaining(now)
            if wait:
                return False, wait, latest

        challenge_scope.filter(
            used_at__isnull=True,
            invalidated_at__isnull=True,
        ).update(invalidated_at=now)

        raw_code = "".join(secrets.choice(OTP_ALPHABET) for _ in range(8))
        challenge = EmailOTP.objects.create(
            email=email,
            user=user,
            purpose=purpose,
            code_hash=make_password(raw_code),
            expires_at=now + timedelta(minutes=5),
        )

    action_label = "verify your new account" if purpose == EmailOTP.PURPOSE_SIGNUP else "reset your password"
    subject = "MoreOres+ Central · Your verification code"
    body = (
        "Hello,\n\n"
        f"Use this 8-character code to {action_label} on MoreOres+ Central:\n\n"
        f"    {raw_code}\n\n"
        "The code expires in 5 minutes and allows up to 5 attempts.\n"
        "If you did not request it, you can safely ignore this email.\n\n"
        "— MoreOres+ Central"
    )
    safe_code = escape(raw_code)
    safe_action = escape(action_label)
    html_body = f"""<!doctype html>
<html lang="en">
<head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"></head>
<body style="margin:0;padding:0;background-color:#0f172a;color:#e2e8f0;font-family:Arial,Helvetica,sans-serif;">
  <table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="width:100%;background-color:#0f172a;margin:0;padding:24px 12px;">
    <tr>
      <td align="center">
        <table role="presentation" width="560" cellpadding="0" cellspacing="0" style="width:100%;max-width:560px;background-color:#1e293b;border:1px solid #334155;border-radius:14px;">
          <tr>
            <td style="padding:32px 28px 28px;">
              <p style="margin:0 0 8px;color:#93c5fd;font-size:13px;font-weight:700;letter-spacing:1px;text-transform:uppercase;">MoreOres+ Central</p>
              <h1 style="margin:0 0 14px;color:#60a5fa;font-size:24px;line-height:1.3;font-weight:700;">Your verification code</h1>
              <p style="margin:0 0 22px;color:#cbd5e1;font-size:15px;line-height:1.6;">Use this code to {safe_action}.</p>
              <table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="width:100%;background-color:#0f172a;border:1px solid #334155;border-radius:10px;">
                <tr>
                  <td align="center" style="padding:22px 12px;">
                    <code style="color:#f8fafc;font-family:ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;font-size:28px;font-weight:700;letter-spacing:6px;line-height:1.4;word-break:break-all;">{safe_code}</code>
                  </td>
                </tr>
              </table>
              <p style="margin:20px 0 6px;color:#fbbf24;font-size:14px;font-weight:700;line-height:1.5;">This code expires in 5 minutes.</p>
              <p style="margin:0;color:#cbd5e1;font-size:14px;line-height:1.5;">You have up to 5 attempts to enter it.</p>
              <p style="margin:22px 0 0;padding-top:18px;border-top:1px solid #334155;color:#94a3b8;font-size:12px;line-height:1.6;">If you didn’t request this code, you can ignore this email.</p>
            </td>
          </tr>
        </table>
        <p style="margin:16px 0 0;color:#64748b;font-size:11px;line-height:1.5;">MoreOres+ Central</p>
      </td>
    </tr>
  </table>
</body>
</html>"""
    if not send_tracker_email(subject, body, [email], html_body=html_body):
        EmailOTP.objects.filter(pk=challenge.pk, used_at__isnull=True).update(invalidated_at=timezone.now())
        return False, 0, challenge
    return True, 0, challenge


def verify_email_otp(challenge_id: int, purpose: str, submitted_code: str, *, email=None, user=None):
    """Check one session-bound challenge and atomically consume or count an attempt."""
    with transaction.atomic():
        try:
            challenge = EmailOTP.objects.select_for_update().get(pk=challenge_id, purpose=purpose)
        except EmailOTP.DoesNotExist:
            return False, "The code is invalid or expired. Request a new code and try again."

        if email is not None and challenge.email.casefold() != email.casefold():
            return False, "The code is invalid or expired. Request a new code and try again."
        if user is not None and challenge.user_id != user.pk:
            return False, "The code is invalid or expired. Request a new code and try again."
        if challenge.used_at or challenge.invalidated_at or challenge.is_expired():
            if not challenge.used_at and not challenge.invalidated_at:
                challenge.invalidated_at = timezone.now()
                challenge.save(update_fields=["invalidated_at"])
            return False, "The code is invalid or expired. Request a new code and try again."
        if challenge.attempts >= 5:
            challenge.invalidated_at = timezone.now()
            challenge.save(update_fields=["invalidated_at"])
            return False, "The code is invalid or expired. Request a new code and try again."

        if not check_password(submitted_code, challenge.code_hash):
            challenge.attempts += 1
            update_fields = ["attempts"]
            if challenge.attempts >= 5:
                challenge.invalidated_at = timezone.now()
                update_fields.append("invalidated_at")
            challenge.save(update_fields=update_fields)
            return False, "The code is invalid or expired. Request a new code and try again."

        challenge.used_at = timezone.now()
        challenge.save(update_fields=["used_at"])
        return True, ""

def validate_uploads(uploads):
    if len(uploads) > MAX_FILE_COUNT:
        return "You can attach up to five files at a time."
    for uploaded in uploads:
        suffix = Path(uploaded.name).suffix.lower()
        if suffix not in ALLOWED_FILE_TYPES:
            return f"{uploaded.name}: use an image, text, log, or zip file."
        if suffix in {".png", ".jpg", ".jpeg", ".gif", ".webp"} and uploaded.size > MAX_MARKDOWN_IMAGE_BYTES:
            return f"{uploaded.name}: images must be 1 MiB or smaller."
        if uploaded.size > MAX_FILE_BYTES:
            return f"{uploaded.name}: each attachment must be 10 MB or smaller."
    return ""


@cache_control(public=True, s_maxage=300, stale_while_revalidate=60)
def sitemap(request):
    ET.register_namespace("", SITEMAP_NAMESPACE)
    root = ET.Element(f"{{{SITEMAP_NAMESPACE}}}urlset")
    pages = [
        ("home", [], None),
        ("issues", [], None),
        ("help_tickets", [], None),
        ("polls", [], None),
        ("suggestions", [], None),
        ("news", [], None),
        ("releases", [], None),
        ("wiki", [], None),
        ("privacy_policy", [], None),
    ]
    pages.extend(
        ("issue_detail", [issue.public_id], issue.updated_at)
        for issue in Issue.objects.all()
    )
    pages.extend(
        ("help_detail", [ticket.pk], ticket.updated_at)
        for ticket in HelpTicket.objects.all()
    )
    pages.extend(
        ("suggestion_detail", [suggestion.pk], suggestion.updated_at)
        for suggestion in FeatureSuggestion.objects.all()
    )
    pages.extend(
        ("news_detail", [post.pk], post.published_at)
        for post in NewsPost.objects.all()
    )
    pages.extend(
        ("wiki_detail", [page.slug], page.updated_at)
        for page in WikiPage.objects.filter(is_published=True)
    )
    for url_name, args, updated_at in pages:
        location = reverse(url_name, args=args)
        url_node = ET.SubElement(root, f"{{{SITEMAP_NAMESPACE}}}url")
        ET.SubElement(url_node, f"{{{SITEMAP_NAMESPACE}}}loc").text = f"{settings.SITE_URL}{location}"
        if updated_at:
            ET.SubElement(url_node, f"{{{SITEMAP_NAMESPACE}}}lastmod").text = updated_at.isoformat()
    xml = ET.tostring(root, encoding="utf-8", xml_declaration=True)
    return HttpResponse(xml, content_type="application/xml; charset=utf-8")


def robots_txt(request):
    body = f"User-agent: *\nAllow: /\nSitemap: {settings.SITE_URL}/sitemap.xml\n"
    return HttpResponse(body, content_type="text/plain; charset=utf-8")


def save_attachments(attachment_model, parent_field, parent, uploads):
    for uploaded in uploads:
        attachment_model.objects.create(
            **{parent_field: parent},
            file=uploaded,
            original_name=Path(uploaded.name).name,
        )

def tracker_email_html(subject, message, sender_name):
    display_message = message.rstrip()
    signature = f"— {sender_name}"
    if display_message.endswith(signature):
        display_message = display_message[:-len(signature)].rstrip()
    safe_subject = escape(subject)
    safe_sender_name = escape(sender_name)
    safe_message = escape(display_message).replace("\r\n", "\n").replace("\r", "\n").replace("\n", "<br>\n")
    return f"""<!doctype html>
<html lang="en">
<head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"></head>
<body style="margin:0;padding:0;background-color:#0f172a;color:#e2e8f0;font-family:Arial,Helvetica,sans-serif;">
  <table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="width:100%;background-color:#0f172a;margin:0;padding:24px 12px;">
    <tr>
      <td align="center">
        <table role="presentation" width="560" cellpadding="0" cellspacing="0" style="width:100%;max-width:560px;background-color:#1e293b;border:1px solid #334155;border-radius:14px;">
          <tr>
            <td style="padding:32px 28px 28px;">
              <p style="margin:0 0 8px;color:#93c5fd;font-size:13px;font-weight:700;letter-spacing:1px;text-transform:uppercase;">{safe_sender_name}</p>
              <h1 style="margin:0 0 18px;color:#60a5fa;font-size:22px;line-height:1.35;font-weight:700;overflow-wrap:anywhere;">{safe_subject}</h1>
              <div style="color:#cbd5e1;font-size:14px;line-height:1.7;overflow-wrap:anywhere;word-break:break-word;">{safe_message}</div>
            </td>
          </tr>
        </table>
      </td>
    </tr>
  </table>
</body>
</html>"""


def send_tracker_email(
    subject,
    message,
    recipient_list,
    html_body: str | None = None,
    sender_name: str = "MoreOres+ Central",
):
    api_key = os.environ.get("BREVO_API_KEY", "").strip()
    sender_email = getattr(settings, "EMAIL_HOST_USER", "").strip()
    if not api_key or not sender_email or not recipient_list:
        return False
    if html_body is None:
        html_body = tracker_email_html(subject, message, sender_name)
    payload = {
        "sender": {"name": sender_name, "email": sender_email},
        "to": [{"email": addr} for addr in recipient_list],
        "subject": subject,
        "textContent": message,
    }
    payload["htmlContent"] = html_body
    payload = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        "https://api.brevo.com/v3/smtp/email",
        data=payload,
        headers={
            "accept": "application/json",
            "api-key": api_key,
            "content-type": "application/json",
            "User-Agent": "Mozilla/5.0",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=8) as resp:
            return 200 <= resp.status < 300
    except urllib.error.HTTPError as exc:
        logger.warning("Brevo email request failed with HTTP status %s", exc.code)
    except Exception:
        logger.exception("Brevo email request failed")
    return False


def send_tracker_email_batch(subject, message, recipient_list, sender_name="MoreOres+ Central"):
    """Send individually addressed transactional emails in Brevo's batch API."""
    api_key = os.environ.get("BREVO_API_KEY", "").strip()
    sender_email = getattr(settings, "EMAIL_HOST_USER", "").strip()
    if not api_key or not sender_email or not recipient_list:
        return False

    html_body = tracker_email_html(subject, message, sender_name)
    for start in range(0, len(recipient_list), 1000):
        message_versions = [
            {"to": [{"email": recipient}]}
            for recipient in recipient_list[start:start + 1000]
        ]
        payload = json.dumps({
            "sender": {"name": sender_name, "email": sender_email},
            "subject": subject,
            "textContent": message,
            "htmlContent": html_body,
            "messageVersions": message_versions,
        }).encode("utf-8")
        req = urllib.request.Request(
            "https://api.brevo.com/v3/smtp/email",
            data=payload,
            headers={
                "accept": "application/json",
                "api-key": api_key,
                "content-type": "application/json",
                "User-Agent": "Mozilla/5.0",
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=8) as resp:
                if not 200 <= resp.status < 300:
                    return False
        except urllib.error.HTTPError as exc:
            logger.warning("Brevo batch email request failed with HTTP status %s", exc.code)
            return False
        except Exception:
            logger.exception("Brevo batch email request failed")
            return False
    return True


def email_preference_enabled(user, preference_field):
    if not user or not getattr(user, "is_authenticated", False):
        return False
    profile = UserProfile.objects.filter(user_id=user.pk).only(preference_field).first()
    return getattr(profile, preference_field, True) if profile else True


def email_address_preference_enabled(email, preference_field):
    if not email:
        return False
    user = get_user_model().objects.filter(is_active=True, email__iexact=email.strip()).first()
    # EMAIL_HOST_USER can be an inbox without a matching site account. Keep the
    # requested owner notification enabled in that case.
    return email_preference_enabled(user, preference_field) if user else True


def send_community_update_emails(request, *, subject, heading, details, target_url, preference_field):
    User = get_user_model()
    users = list(
        User.objects.filter(is_active=True)
        .exclude(email__isnull=True)
        .exclude(email__exact="")
        .values_list("pk", "email")
    )
    if not users:
        return

    user_ids = [user_id for user_id, _ in users]
    preferences = dict(
        UserProfile.objects.filter(user_id__in=user_ids).values_list("user_id", preference_field)
    )
    recipient_map = {}
    for user_id, email in users:
        address = email.strip()
        if address and preferences.get(user_id, True):
            recipient_map.setdefault(address.casefold(), address)
    recipients = list(recipient_map.values())
    if not recipients:
        return

    absolute_target = request.build_absolute_uri(target_url)
    preference_url = request.build_absolute_uri(reverse("profile"))
    clean_details = (details or "").strip()
    message_lines = ["A new MoreOres+ Central update is available.", "", heading]
    if clean_details:
        message_lines.extend(["", clean_details])
    message_lines.extend([
        "",
        "Read it here:",
        absolute_target,
        "",
        "Manage email preferences:",
        preference_url,
        "",
        "— MoreOres+ Central",
    ])
    message = "\n".join(message_lines)
    if not send_tracker_email_batch(subject, message, recipients, sender_name="MoreOres+ Central"):
        logger.warning("Could not send a community update email batch.")



class TrackerLoginView(LoginView):
    template_name = "registration/login.html"
    redirect_authenticated_user = True


class TrackerLogoutView(LogoutView):
    http_method_names = ["post", "options"]


def signup(request):
    if request.user.is_authenticated:
        return redirect("home")
    form = SignupForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        UserModel = get_user_model()
        state = SiteState.objects.get(pk=1)
        is_first_account = not state.admin_bootstrapped and not UserModel.objects.exists()
        admin_setup_approved = settings.DEBUG or not is_first_account
        if is_first_account and not settings.DEBUG:
            provided_code = form.cleaned_data.get("admin_setup_code", "")
            setup_code = settings.FIRST_ADMIN_SETUP_CODE
            if not setup_code or not secrets.compare_digest(provided_code.encode("utf-8"), setup_code.encode("utf-8")):
                form.add_error(None, "The first account needs the one-time administrator setup code configured on the server.")
                return render(request, "registration/signup.html", {
                    "form": form,
                    "is_first_account": True,
                    "debug": settings.DEBUG,
                })
            admin_setup_approved = True

        pending_user = form.save(commit=False)
        request.session["pending_signup"] = {
            "username": pending_user.username,
            "email": form.cleaned_data["email"],
            "password_hash": pending_user.password,
            "admin_setup_approved": admin_setup_approved,
        }
        request.session.set_expiry(30 * 60)
        sent, wait, challenge = issue_email_otp(
            form.cleaned_data["email"], EmailOTP.PURPOSE_SIGNUP
        )
        if challenge:
            request.session["signup_otp_id"] = challenge.pk
        if sent:
            messages.info(request, "A verification code was sent to your email address.")
        elif wait:
            messages.info(request, "A verification code was recently requested. Use it or wait for the resend timer.")
        else:
            messages.error(request, "We could not send the email right now. You can try again when the resend timer ends.")
        return redirect("signup_verify")

    state = SiteState.objects.get(pk=1)
    is_first_account = not state.admin_bootstrapped and not get_user_model().objects.exists()
    return render(request, "registration/signup.html", {
        "form": form,
        "is_first_account": is_first_account,
        "debug": settings.DEBUG,
    })


def signup_verify_view(request):
    if request.user.is_authenticated:
        return redirect("home")

    pending = request.session.get("pending_signup")
    if not pending:
        return redirect("signup")

    email = pending["email"]
    challenge_id = request.session.get("signup_otp_id")
    challenge = EmailOTP.objects.filter(
        pk=challenge_id,
        email__iexact=email,
        purpose=EmailOTP.PURPOSE_SIGNUP,
    ).first() if challenge_id else None

    if request.method == "POST" and request.POST.get("action") == "resend":
        sent, wait, new_challenge = issue_email_otp(email, EmailOTP.PURPOSE_SIGNUP)
        if new_challenge:
            request.session["signup_otp_id"] = new_challenge.pk
        if sent:
            messages.success(request, "A new verification code was sent to your email address.")
        elif wait:
            messages.warning(request, f"Please wait {wait} seconds before requesting another code.")
        else:
            messages.error(request, "We could not send the email right now. Please try again when the timer ends.")
        return redirect("signup_verify")

    form = EmailOTPCodeForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        UserModel = get_user_model()
        from allauth.account.models import EmailAddress

        error = ""
        user = None
        with transaction.atomic():
            state = SiteState.objects.select_for_update().get(pk=1)
            is_first_account = not state.admin_bootstrapped and not UserModel.objects.exists()
            if UserModel.objects.filter(username__iexact=pending["username"]).exists():
                error = "That username was just taken. Please start signup again."
            elif UserModel.objects.filter(email__iexact=email).exists() or EmailAddress.objects.filter(email__iexact=email).exists():
                error = "An account with this email address was just created. Please log in instead."
            elif is_first_account and not pending.get("admin_setup_approved") and not settings.DEBUG:
                error = "The first account needs the administrator setup code. Please restart signup."
            elif not challenge_id:
                error = "The code is invalid or expired. Request a new code and try again."
            else:
                ok, error = verify_email_otp(
                    challenge_id,
                    EmailOTP.PURPOSE_SIGNUP,
                    form.cleaned_data["otp_code"],
                    email=email,
                )
                if ok:
                    user = UserModel(
                        username=pending["username"],
                        email=email,
                        password=pending["password_hash"],
                        is_staff=is_first_account,
                        is_superuser=is_first_account,
                    )
                    user.save()
                    EmailAddress.objects.create(
                        user=user,
                        email=email,
                        primary=True,
                        verified=True,
                    )
                    if is_first_account:
                        state.admin_bootstrapped = True
                        state.save(update_fields=["admin_bootstrapped"])

        if error:
            messages.error(request, error)
        else:
            request.session.pop("pending_signup", None)
            request.session.pop("signup_otp_id", None)
            login(request, user, backend="django.contrib.auth.backends.ModelBackend")
            if user.is_superuser:
                messages.success(request, "Email verified. Your account is the MoreOres+ Central administrator.")
            else:
                messages.success(request, "Email verified and account created. Welcome to MoreOres+ Central.")
            return redirect("home")
    elif request.method == "POST":
        if form.errors.get("otp_code") and challenge_id:
            verify_email_otp(
                challenge_id,
                EmailOTP.PURPOSE_SIGNUP,
                "",
                email=email,
            )
        messages.error(request, "Enter the 8-character code from your email.")

    challenge = EmailOTP.objects.filter(
        pk=request.session.get("signup_otp_id"),
        email__iexact=email,
        purpose=EmailOTP.PURPOSE_SIGNUP,
    ).first() if request.session.get("signup_otp_id") else None
    return render(request, "tracker/signup_verify.html", {
        "form": form,
        "email": email,
        "cooldown": challenge.cooldown_remaining() if challenge else 0,
    })


def _find_password_reset_user(identifier):
    UserModel = get_user_model()
    matches = list(
        UserModel.objects.filter(
            Q(username__iexact=identifier) | Q(email__iexact=identifier),
            is_active=True,
        ).exclude(email="").distinct()[:2]
    )
    if len(matches) == 1 and matches[0].email.strip():
        return matches[0]
    return None


def _reset_challenge_state(request):
    pending = request.session.get("password_reset") or {}
    UserModel = get_user_model()
    user = UserModel.objects.filter(pk=pending.get("user_id"), is_active=True).first() if pending.get("user_id") else None
    challenge = EmailOTP.objects.filter(
        pk=pending.get("otp_id"),
        purpose=EmailOTP.PURPOSE_RESET,
        user=user,
    ).first() if user and pending.get("otp_id") else None
    if challenge:
        cooldown = challenge.cooldown_remaining()
    else:
        resend_after = pending.get("resend_after", 0)
        cooldown = max(0, int(float(resend_after) - timezone.now().timestamp() + 0.999))
    return pending, user, challenge, cooldown


def forgot_password_view(request):
    if request.user.is_authenticated:
        return redirect("home")

    form = ForgotPasswordForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        user = _find_password_reset_user(form.cleaned_data["identifier"].strip())
        now = timezone.now()
        challenge = None
        if user:
            sent, wait, challenge = issue_email_otp(user.email, EmailOTP.PURPOSE_RESET, user=user)
            if not challenge:
                challenge = EmailOTP.objects.filter(
                    user=user,
                    purpose=EmailOTP.PURPOSE_RESET,
                ).order_by("-created_at").first()
            resend_after = now.timestamp() + (wait or 60)
        else:
            resend_after = now.timestamp() + 60

        request.session["password_reset"] = {
            "user_id": user.pk if user else None,
            "otp_id": challenge.pk if challenge else None,
            "resend_after": resend_after,
        }
        request.session.set_expiry(30 * 60)
        messages.info(request, "If an active account matches those details, an email with next steps will arrive shortly.")
        return redirect("reset_password_verify")

    return render(request, "tracker/forgot_password.html", {"form": form})


def reset_password_verify_view(request):
    if request.user.is_authenticated:
        return redirect("home")

    pending, user, challenge, cooldown = _reset_challenge_state(request)
    if not pending:
        return redirect("forgot_password")

    if request.method == "POST" and request.POST.get("action") == "resend":
        now = timezone.now()
        if user:
            sent, wait, new_challenge = issue_email_otp(user.email, EmailOTP.PURPOSE_RESET, user=user)
            if new_challenge:
                pending["otp_id"] = new_challenge.pk
            if wait:
                pending["resend_after"] = now.timestamp() + wait
            else:
                pending["resend_after"] = now.timestamp() + 60
        else:
            pending["resend_after"] = now.timestamp() + 60
        request.session["password_reset"] = pending
        messages.info(request, "If an active account matches those details, you can use the recent code or request another when the timer ends.")
        return redirect("reset_password_verify")

    form = PasswordResetOTPForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        if not user or not challenge:
            messages.error(request, "The code is invalid or expired. Request a new code and try again.")
        else:
            with transaction.atomic():
                locked_user = get_user_model().objects.select_for_update().filter(pk=user.pk, is_active=True).first()
                if not locked_user:
                    verified = False
                else:
                    verified, _ = verify_email_otp(
                        challenge.pk,
                        EmailOTP.PURPOSE_RESET,
                        form.cleaned_data["otp_code"],
                        email=locked_user.email,
                        user=locked_user,
                    )
                    if verified:
                        locked_user.set_password(form.cleaned_data["new_password"])
                        locked_user.save(update_fields=["password"])
            if verified:
                request.session.pop("password_reset", None)
                messages.success(request, "Your password has been reset. You can now log in.")
                return redirect("login")
            messages.error(request, "The code is invalid or expired. Request a new code and try again.")
    elif request.method == "POST":
        if form.errors.get("otp_code") and user and challenge:
            with transaction.atomic():
                locked_user = get_user_model().objects.select_for_update().filter(pk=user.pk, is_active=True).first()
                if locked_user:
                    verify_email_otp(
                        challenge.pk,
                        EmailOTP.PURPOSE_RESET,
                        "",
                        email=locked_user.email,
                        user=locked_user,
                    )
        messages.error(request, "Please correct the errors below.")

    _, user, challenge, cooldown = _reset_challenge_state(request)
    return render(request, "tracker/reset_password.html", {
        "form": form,
        "cooldown": cooldown,
    })

@require_POST
def guest_mode(request):
    request.session["guest_mode"] = True
    messages.info(request, "Continuing as a guest. You can still report and comment on issues.")
    return redirect("home")


def home(request):
    releases, releases_available = get_releases()
    site_settings = {
        row.modrinth_version_id: row
        for row in ReleaseSiteSettings.objects.filter(is_featured=True)
    }
    featured_releases = [
        {**version, "is_featured": version.get("id") in site_settings}
        for version in releases
        if version.get("id") in site_settings
    ]
    featured_curseforge_ids = set(
        CurseForgeFeaturedRelease.objects.filter(is_featured=True).values_list("file_id", flat=True)
    )
    if featured_curseforge_ids:
        listed_modrinth_ids = {str(version.get("id")) for version in releases if version.get("id")}
        linked_curseforge_ids = {
            str(file_id)
            for record in ReleaseSiteSettings.objects.filter(modrinth_version_id__in=listed_modrinth_ids)
            for file_id in (record.curseforge_file_ids or [])
        }
        curseforge_releases, _ = get_curseforge_releases()
        featured_releases.extend(
            {**version, "is_featured": True}
            for version in curseforge_releases
            if str(version.get("id")) in featured_curseforge_ids
            and str(version.get("id")) not in linked_curseforge_ids
        )
        missing_download_urls = [
            version for version in featured_releases
            if version.get("platform") == "curseforge" and not version.get("download_url")
        ]
        if missing_download_urls:
            with ThreadPoolExecutor(max_workers=min(8, len(missing_download_urls))) as pool:
                download_urls = pool.map(
                    lambda version: get_curseforge_file_download_url(version["project_id"], version["id"]),
                    missing_download_urls,
                )
                for version, download_url in zip(missing_download_urls, download_urls):
                    version["download_url"] = download_url
    featured_releases.sort(
        key=lambda item: item["published"].isoformat() if item.get("published") else "",
        reverse=True,
    )
    return render(request, "tracker/landing.html", {
        "featured_releases": featured_releases,
        "releases_available": releases_available,
        "feature_banners": [
            {"title": "Tier I gemstones", "slug": "tier-1-gemstones", "image": "tracker/wiki/tier-i-gems.png", "description": "Explore gemstone blocks and ore generation levels."},
            {"title": "Gem Purifier", "slug": "gem-purifier", "image": "tracker/wiki/gem-purifier-gui.png", "description": "Turn raw gems into polished gems."},
            {"title": "Tier II gemstones", "slug": "tier-2-gemstones", "image": "tracker/wiki/tier-ii-gems.png", "description": "Find crystallization recipes and gemstone blocks."},
            {"title": "Gem Crystallizer", "slug": "gem-crystallizer", "image": "tracker/wiki/gem-crystallizer-gui.png", "description": "Process gems using Radiant Dust and energy."},
            {"title": "Blocks & Energy Items", "slug": "blocks-and-energy", "image": "tracker/wiki/tier-ii-gems.png", "description": "Explore gemstone blocks, energy items, and Ruby Lamps."},
            {"title": "Armor, Tools & Smithing", "slug": "armor-and-tools", "image": "tracker/wiki/equipment-sets.png", "description": "Learn about equipment sets and upgrade templates."},
            {"title": "Other Items & Combat", "slug": "other-items-and-combat", "image": "tracker/wiki/radiant-equipment.png", "description": "Explore special items, weapons, and their effects."},
            {"title": "Villagers, Loot & Announcements", "slug": "villagers-loot-and-notifications", "image": "tracker/wiki/ruby-equipment.png", "description": "Find trades, chest loot, armor trims, and in-game notices."},
        ],
    })


def issues(request):
    status = request.GET.get("status", "open")
    if status not in {"open", "closed", "all"}:
        status = "open"
    issues = Issue.objects.select_related("created_by").prefetch_related("comments")
    if status != "all":
        issues = issues.filter(status=status)
    query = request.GET.get("q", "").strip()
    if query:
        issues = issues.filter(title__icontains=query) | issues.filter(public_id__icontains=query) | issues.filter(description__icontains=query)
    return render(request, "tracker/home.html", {
        "issues": issues.distinct(),
        "status": status,
        "query": query,
        "issue_form": IssueForm(),
        "status_options": [("open", "Open"), ("closed", "Closed"), ("all", "All")],
        "suggested_versions": ["1.21.6", "1.21.7", "1.21.8", "1.21.9", "1.21.10", "1.21.11", "26.1", "26.2", "26.3", "26.4", "26.4.1"],
    })


def create_issue(request):
    if request.method != "POST":
        return redirect("issues")
    form = IssueForm(request.POST)
    uploads = request.FILES.getlist("files")
    upload_error = validate_uploads(uploads)
    if upload_error:
        messages.error(request, upload_error)
        return redirect("issues")
    if not form.is_valid():
        for errors in form.errors.values():
            for error in errors:
                messages.error(request, error)
        return redirect("issues")

    with transaction.atomic():
        issue = form.save(commit=False)
        sequence, _ = TicketSequence.objects.select_for_update().get_or_create(loader=issue.loader, version=issue.version)
        sequence.last_number += 1
        sequence.save(update_fields=["last_number"])
        prefix = MOD_LOADER_PREFIXES[issue.loader]
        issue.number = sequence.last_number
        issue.public_id = f"{prefix}-{issue.version}-{issue.number}"
        if request.user.is_authenticated:
            issue.created_by = request.user
            issue.reporter_name = request.user.username
        else:
            issue.reporter_name = request.POST.get("guest_name", "").strip()[:80] or "Guest"
        issue.save()
        for uploaded in uploads:
            Attachment.objects.create(issue=issue, file=uploaded, original_name=Path(uploaded.name).name)
        initial_comment = request.POST.get("initial_comment", "").strip()
        if initial_comment:
            Comment.objects.create(
                issue=issue,
                author=request.user if request.user.is_authenticated else None,
                author_name=issue.reporter_name,
                body=initial_comment[:5000],
            )

    if request.user.is_authenticated and getattr(request.user, "email", "") and email_preference_enabled(request.user, "email_issue_updates"):
        issue_url = request.build_absolute_uri(f"/issues/{issue.public_id}/")
        send_tracker_email(
            subject=f"[{issue.public_id}] Ticket Created: {issue.title}",
            message=(
                f"Hi {request.user.username},\n\n"
                f"Your bug report for MoreOres+ has been created!\n\n"
                f"Ticket ID: {issue.public_id}\n"
                f"Loader / Version: {issue.get_loader_display()} {issue.version}\n"
                f"Title: {issue.title}\n"
                f"Status: Open\n\n"
                f"View or comment on your ticket here:\n{issue_url}\n\n"
                f"— MoreOres+ Issue Tracker"
            ),
            recipient_list=[request.user.email],
            sender_name="MoreOres+ Issue Tracker",
        )

    messages.success(request, f"Issue {issue.public_id} was created.")
    return redirect("issue_detail", public_id=issue.public_id)


def issue_detail(request, public_id):
    issue = Issue.objects.prefetch_related("attachments", "comments__attachments").filter(public_id=public_id).first()
    if issue is None:
        alias = get_object_or_404(IssueAlias.objects.select_related("issue"), public_id=public_id)
        return redirect("issue_detail", public_id=alias.issue.public_id, permanent=True)
    return render(request, "tracker/detail.html", {"issue": issue, "comment_form": CommentForm()})

@require_POST
def add_comment(request, public_id):
    issue = get_object_or_404(Issue, public_id=public_id)
    form = CommentForm(request.POST)
    uploads = request.FILES.getlist("files")
    upload_error = validate_uploads(uploads)
    if upload_error:
        messages.error(request, upload_error)
        return redirect("issue_detail", public_id=public_id)
    if form.is_valid():
        if request.user.is_authenticated:
            author = request.user
            author_name = request.user.username
        else:
            author = None
            author_name = form.cleaned_data["guest_name"].strip() or "Guest"
        comment_body = form.cleaned_data["body"]
        comment = Comment.objects.create(issue=issue, author=author, author_name=author_name[:80], body=comment_body)
        save_attachments(CommentAttachment, "comment", comment, uploads)
        issue.save(update_fields=["updated_at"])

        recipients = set()
        if (
            issue.created_by
            and getattr(issue.created_by, "email", "")
            and issue.created_by != author
            and email_preference_enabled(issue.created_by, "email_issue_updates")
        ):
            recipients.add(issue.created_by.email)
        if (
            settings.EMAIL_HOST_USER
            and (not author or (author.email or "").casefold() != settings.EMAIL_HOST_USER.casefold())
            and email_address_preference_enabled(settings.EMAIL_HOST_USER, "email_issue_updates")
        ):
            recipients.add(settings.EMAIL_HOST_USER)

        if recipients:
            issue_url = request.build_absolute_uri(f"/issues/{issue.public_id}/")
            for recipient in recipients:
                send_tracker_email(
                    subject=f"[{issue.public_id}] New Comment: {issue.title}",
                    message=(
                        f"{author_name} commented on ticket {issue.public_id} ({issue.title}):\n\n"
                        f"\"{comment_body}\"\n\n"
                        f"View and reply here:\n{issue_url}\n\n"
                        f"— MoreOres+ Issue Tracker"
                    ),
                    recipient_list=[recipient],
                    sender_name="MoreOres+ Issue Tracker",
                )

        messages.success(request, "Comment added.")
    else:
        messages.error(request, "Enter a comment before submitting.")
    return redirect("issue_detail", public_id=public_id)

def is_admin(user):
    return user.is_authenticated and user.is_staff

@user_passes_test(is_admin)
@require_POST
def change_status(request, public_id):
    issue = get_object_or_404(Issue, public_id=public_id)
    new_status = request.POST.get("status")
    if new_status not in {"open", "closed"}:
        raise PermissionDenied
    issue.status = new_status
    issue.save(update_fields=["status", "updated_at"])

    status_label = issue.get_status_display()
    if (
        issue.created_by
        and getattr(issue.created_by, "email", "")
        and issue.created_by != request.user
        and email_preference_enabled(issue.created_by, "email_issue_updates")
    ):
        issue_url = request.build_absolute_uri(f"/issues/{issue.public_id}/")
        send_tracker_email(
            subject=f"[{issue.public_id}] Status Updated ({status_label}): {issue.title}",
            message=(
                f"Hi {issue.reporter_name},\n\n"
                f"The status of your MoreOres+ ticket {issue.public_id} has been updated to {status_label}.\n\n"
                f"Ticket ID: {issue.public_id}\n"
                f"Title: {issue.title}\n"
                f"New Status: {status_label}\n\n"
                f"View your ticket here:\n{issue_url}\n\n"
                f"— MoreOres+ Issue Tracker"
            ),
            recipient_list=[issue.created_by.email],
            sender_name="MoreOres+ Issue Tracker",
        )

    messages.success(request, f"Issue {issue.public_id} marked {status_label.lower()}.")
    return redirect("issue_detail", public_id=public_id)


def download_attachment(request, attachment_id):
    attachment = get_object_or_404(Attachment.objects.select_related("issue"), pk=attachment_id)
    try:
        file_handle = attachment.file.open("rb")
    except (OSError, ValueError):
        raise Http404("Attachment file is missing.")
    return FileResponse(file_handle, as_attachment=True, filename=attachment.original_name)


def download_file_attachment(request, attachment_model, attachment_id):
    attachment = get_object_or_404(attachment_model, pk=attachment_id)
    try:
        file_handle = attachment.file.open("rb")
    except (OSError, ValueError):
        raise Http404("Attachment file is missing.")
    return FileResponse(file_handle, as_attachment=True, filename=attachment.original_name)


def download_comment_attachment(request, attachment_id):
    return download_file_attachment(request, CommentAttachment, attachment_id)


def download_suggestion_attachment(request, attachment_id):
    return download_file_attachment(request, SuggestionAttachment, attachment_id)


def download_suggestion_comment_attachment(request, attachment_id):
    return download_file_attachment(request, SuggestionCommentAttachment, attachment_id)


def download_poll_option_attachment(request, attachment_id):
    return download_file_attachment(request, PollOptionAttachment, attachment_id)


def download_news_attachment(request, attachment_id):
    return download_file_attachment(request, NewsAttachment, attachment_id)


def suggestions(request):
    query = request.GET.get("q", "").strip()
    queryset = FeatureSuggestion.objects.select_related("created_by").prefetch_related("comments")
    if query:
        queryset = queryset.filter(title__icontains=query) | queryset.filter(description__icontains=query)
    return render(request, "tracker/suggestions.html", {
        "suggestions": queryset.distinct(),
        "query": query,
        "suggestion_form": FeatureSuggestionForm(),
    })


@require_POST
def create_suggestion(request):
    uploads = request.FILES.getlist("files")
    upload_error = validate_uploads(uploads)
    if upload_error:
        messages.error(request, upload_error)
        return redirect("suggestions")
    form = FeatureSuggestionForm(request.POST)
    if not form.is_valid():
        for errors in form.errors.values():
            for error in errors:
                messages.error(request, error)
        return redirect("suggestions")
    suggestion = form.save(commit=False)
    if request.user.is_authenticated:
        suggestion.created_by = request.user
        suggestion.author_name = request.user.username
    else:
        suggestion.author_name = request.POST.get("guest_name", "").strip()[:80] or "Guest"
    suggestion.save()
    save_attachments(SuggestionAttachment, "suggestion", suggestion, uploads)
    initial_comment = request.POST.get("initial_comment", "").strip()
    if initial_comment:
        SuggestionComment.objects.create(
            suggestion=suggestion,
            author=request.user if request.user.is_authenticated else None,
            author_name=suggestion.author_name,
            body=initial_comment[:5000],
        )
    post_label = suggestion.get_post_type_display()
    owner_email = settings.EMAIL_HOST_USER.strip()
    if owner_email and email_address_preference_enabled(owner_email, "email_suggestion_updates"):
        suggestion_url = request.build_absolute_uri(reverse("suggestion_detail", args=[suggestion.pk]))
        send_tracker_email(
            subject=f"New {post_label}: {suggestion.title}",
            message=(
                f"{suggestion.author_name} posted new {post_label.lower()}.\n\n"
                f"Title: {suggestion.title}\n\n"
                f"{suggestion.description[:4000]}\n\n"
                f"View the suggestion:\n{suggestion_url}\n\n"
                f"— MoreOres+ Central"
            ),
            recipient_list=[owner_email],
            sender_name="MoreOres+ Feedback & Suggestions",
        )
    messages.success(request, f"{post_label} posted.")
    return redirect("suggestion_detail", suggestion_id=suggestion.pk)


def suggestion_detail(request, suggestion_id):
    suggestion = get_object_or_404(
        FeatureSuggestion.objects.select_related("created_by").prefetch_related("attachments", "comments__attachments"),
        pk=suggestion_id,
    )
    return render(request, "tracker/suggestion_detail.html", {
        "suggestion": suggestion,
        "comment_form": CommentForm(),
    })


@require_POST
def add_suggestion_comment(request, suggestion_id):
    suggestion = get_object_or_404(FeatureSuggestion, pk=suggestion_id)
    uploads = request.FILES.getlist("files")
    upload_error = validate_uploads(uploads)
    if upload_error:
        messages.error(request, upload_error)
        return redirect("suggestion_detail", suggestion_id=suggestion_id)
    form = CommentForm(request.POST)
    if not form.is_valid():
        messages.error(request, "Enter a comment before submitting.")
        return redirect("suggestion_detail", suggestion_id=suggestion_id)
    author = request.user if request.user.is_authenticated else None
    author_name = request.user.username if author else form.cleaned_data["guest_name"].strip() or "Guest"
    comment = SuggestionComment.objects.create(
        suggestion=suggestion,
        author=author,
        author_name=author_name[:80],
        body=form.cleaned_data["body"],
    )
    save_attachments(SuggestionCommentAttachment, "comment", comment, uploads)
    suggestion.save(update_fields=["updated_at"])
    messages.success(request, "Comment added.")
    return redirect("suggestion_detail", suggestion_id=suggestion_id)


def help_tickets(request):
    query = request.GET.get("q", "").strip()
    queryset = HelpTicket.objects.select_related("created_by").prefetch_related("comments")
    if query:
        queryset = queryset.filter(title__icontains=query) | queryset.filter(description__icontains=query)
    return render(request, "tracker/help.html", {
        "tickets": queryset.distinct(),
        "query": query,
        "help_form": HelpTicketForm(user=request.user),
    })


@require_POST
def create_help_ticket(request):
    form = HelpTicketForm(request.POST, user=request.user)
    if not form.is_valid():
        for errors in form.errors.values():
            for error in errors:
                messages.error(request, error)
        return redirect("help_tickets")

    ticket = form.save(commit=False)
    if request.user.is_authenticated:
        ticket.created_by = request.user
        ticket.requester_name = request.user.username
        ticket.requester_email = form.cleaned_data["email"] or (request.user.email or "").strip()
    else:
        ticket.requester_name = request.POST.get("guest_name", "").strip()[:80] or "Guest"
        ticket.requester_email = form.cleaned_data["email"]
    ticket.save()

    email_sent = False
    if ticket.requester_email:
        ticket_url = request.build_absolute_uri(reverse("help_detail", args=[ticket.pk]))
        email_sent = send_tracker_email(
            subject=f"We received your help request: {ticket.title}",
            message=(
                f"Hi {ticket.requester_name},\n\n"
                "Your help request has been created on MoreOres+ Central.\n\n"
                f"Subject: {ticket.title}\n"
                "Status: Open\n\n"
                "You can view the request and follow the community discussion here:\n"
                f"{ticket_url}\n\n"
                "— MoreOres+ Central"
            ),
            recipient_list=[ticket.requester_email],
            sender_name="MoreOres+ Help Desk",
        )

    if email_sent:
        messages.success(request, f"Help ticket created. A confirmation was sent to {ticket.requester_email}.")
    else:
        messages.warning(request, "Help ticket created, but the confirmation email could not be sent. Please save this page link.")
    return redirect("help_detail", ticket_id=ticket.pk)


def help_detail(request, ticket_id):
    ticket = get_object_or_404(
        HelpTicket.objects.select_related("created_by").prefetch_related("comments"),
        pk=ticket_id,
    )
    return render(request, "tracker/help_detail.html", {
        "ticket": ticket,
        "comment_form": CommentForm(),
    })


@require_POST
def add_help_comment(request, ticket_id):
    ticket = get_object_or_404(HelpTicket, pk=ticket_id)
    form = CommentForm(request.POST)
    if not form.is_valid():
        messages.error(request, "Enter a comment before submitting.")
        return redirect("help_detail", ticket_id=ticket_id)

    author = request.user if request.user.is_authenticated else None
    author_name = request.user.username if author else form.cleaned_data["guest_name"].strip() or "Guest"
    HelpComment.objects.create(
        ticket=ticket,
        author=author,
        author_name=author_name[:80],
        body=form.cleaned_data["body"],
    )
    ticket.save(update_fields=["updated_at"])
    messages.success(request, "Comment added.")
    return redirect("help_detail", ticket_id=ticket_id)


@user_passes_test(is_admin)
@require_POST
def change_help_status(request, ticket_id):
    ticket = get_object_or_404(HelpTicket, pk=ticket_id)
    status = request.POST.get("status")
    if status not in {choice[0] for choice in HelpTicket.STATUS_CHOICES}:
        raise PermissionDenied
    ticket.status = status
    ticket.save(update_fields=["status", "updated_at"])
    messages.success(request, f"Help ticket marked {ticket.get_status_display().lower()}.")
    return redirect("help_detail", ticket_id=ticket_id)


@user_passes_test(is_admin)
@require_POST
def change_suggestion_status(request, suggestion_id):
    suggestion = get_object_or_404(FeatureSuggestion, pk=suggestion_id)
    status = request.POST.get("status")
    if status not in {choice[0] for choice in FeatureSuggestion.STATUS_CHOICES}:
        raise PermissionDenied
    suggestion.status = status
    suggestion.save(update_fields=["status", "updated_at"])
    messages.success(request, f"Suggestion marked {suggestion.get_status_display().lower()}.")
    return redirect("suggestion_detail", suggestion_id=suggestion_id)


def polls(request):
    queryset = FeaturePoll.objects.prefetch_related(
        "options__votes",
        "options__attachments",
        "comments__author",
    )
    poll_entries = []
    for poll in queryset:
        options = list(poll.options.all())
        vote_records = {option.pk: sorted(option.votes.all(), key=lambda vote: vote.created_at, reverse=True) for option in options}
        total_votes = sum(len(vote_records[option.pk]) for option in options)
        poll_entries.append({
            "poll": poll,
            "total_votes": total_votes,
            "options": [{
                "option": option,
                "votes": len(vote_records[option.pk]),
                "percent": round(len(vote_records[option.pk]) * 100 / total_votes) if total_votes else 0,
                "vote_records": vote_records[option.pk],
                "attachments": list(option.attachments.all()),
            } for option in options],
        })
    user_vote = PollVote.objects.select_related("poll", "option").filter(user=request.user).first() if request.user.is_authenticated else None
    return render(request, "tracker/polls.html", {
        "poll_entries": poll_entries,
        "user_vote": user_vote,
        "poll_form": PollForm(initial={"option_count": 2}),
        "option_forms": [PollOptionForm(prefix=f"option-{index}") for index in range(2)],
        "active_poll_count": FeaturePoll.objects.filter(is_active=True).count(),
    })


@user_passes_test(is_admin)
@require_POST
def create_poll(request):
    form = PollForm(request.POST)
    if not form.is_valid():
        for errors in form.errors.values():
            for error in errors:
                messages.error(request, error)
        return redirect("polls")
    option_forms = [
        PollOptionForm(request.POST, prefix=f"option-{index}")
        for index in range(form.cleaned_data["option_count"])
    ]
    if not all(option_form.is_valid() for option_form in option_forms):
        for option_form in option_forms:
            for errors in option_form.errors.values():
                for error in errors:
                    messages.error(request, error)
        return redirect("polls")

    option_labels = [option_form.cleaned_data["label"] for option_form in option_forms]
    if len({label.casefold() for label in option_labels}) != len(option_labels):
        messages.error(request, "Poll choice names must be unique.")
        return redirect("polls")

    files_by_option = [
        request.FILES.getlist(f"option-files-{index}")
        for index in range(len(option_forms))
    ]
    upload_error = validate_uploads([uploaded for files in files_by_option for uploaded in files])
    if upload_error:
        messages.error(request, upload_error)
        return redirect("polls")

    with transaction.atomic():
        SiteState.objects.select_for_update().get(pk=1)
        active_count = FeaturePoll.objects.filter(is_active=True).count()
        if active_count >= 4:
            messages.error(request, "There can be at most four active polls. Close a poll before creating another.")
            return redirect("polls")
        poll = form.save(commit=False)
        poll.created_by = request.user
        poll.save()
        for position, option_form in enumerate(option_forms):
            option = PollOption.objects.create(
                poll=poll,
                label=option_form.cleaned_data["label"],
                description=option_form.cleaned_data["description"],
                position=position,
            )
            save_attachments(PollOptionAttachment, "option", option, files_by_option[position])
    send_community_update_emails(
        request,
        subject=f"New Feature Poll: {poll.title}",
        heading=f"New poll: {poll.title}",
        details=poll.description or "A new feature poll is open for voting.",
        target_url=f"{reverse('polls')}#poll-{poll.pk}",
        preference_field="email_poll_updates",
    )
    messages.success(request, "Feature poll created.")
    return redirect("polls")


@user_passes_test(is_admin)
@require_POST
def set_poll_active(request, poll_id):
    poll = get_object_or_404(FeaturePoll, pk=poll_id)
    active = request.POST.get("active") == "1"
    with transaction.atomic():
        SiteState.objects.select_for_update().get(pk=1)
        if active and not poll.is_active and FeaturePoll.objects.filter(is_active=True).count() >= 4:
            messages.error(request, "There can be at most four active polls.")
            return redirect("polls")
        poll.is_active = active
        poll.save(update_fields=["is_active"])
    messages.success(request, "Poll activated." if active else "Poll closed.")
    return redirect("polls")


@login_required
@require_POST
def cast_vote(request, poll_id):
    poll = get_object_or_404(FeaturePoll, pk=poll_id, is_active=True)
    option = get_object_or_404(PollOption, pk=request.POST.get("option"), poll=poll)
    vote, created = PollVote.objects.get_or_create(user=request.user, defaults={"poll": poll, "option": option})
    if not created:
        if vote.poll_id != poll.pk:
            messages.error(request, f"You have already used your vote on “{vote.poll.title}”. You can change your choice there.")
            return redirect("polls")
        vote.option = option
        vote.save(update_fields=["option", "updated_at"])
    messages.success(request, "Your vote was recorded." if created else "Your vote was updated.")
    return redirect("polls")


@require_POST
def add_poll_comment(request, poll_id):
    poll = get_object_or_404(FeaturePoll, pk=poll_id)
    form = CommentForm(request.POST)
    if not form.is_valid():
        messages.error(request, "Enter a comment before submitting.")
        return redirect(f"{reverse('polls')}#poll-{poll.pk}")

    author = request.user if request.user.is_authenticated else None
    author_name = request.user.username if author else form.cleaned_data["guest_name"].strip() or "Guest"
    PollComment.objects.create(
        poll=poll,
        author=author,
        author_name=author_name[:80],
        body=form.cleaned_data["body"],
    )
    messages.success(request, "Comment added.")
    return redirect(f"{reverse('polls')}#poll-{poll.pk}")


def news(request):
    return render(request, "tracker/news.html", {
        "posts": NewsPost.objects.select_related("author").prefetch_related("comments").all(),
        "news_form": NewsPostForm(),
    })


def news_detail(request, post_id):
    post = get_object_or_404(
        NewsPost.objects.select_related("author").prefetch_related("attachments", "comments__author"),
        pk=post_id,
    )
    return render(request, "tracker/news_detail.html", {
        "post": post,
        "comment_form": CommentForm(),
    })


@require_POST
def add_news_comment(request, post_id):
    post = get_object_or_404(NewsPost, pk=post_id)
    form = CommentForm(request.POST)
    if not form.is_valid():
        messages.error(request, "Enter a comment before submitting.")
        return redirect("news_detail", post_id=post_id)

    author = request.user if request.user.is_authenticated else None
    author_name = request.user.username if author else form.cleaned_data["guest_name"].strip() or "Guest"
    NewsComment.objects.create(
        news_post=post,
        author=author,
        author_name=author_name[:80],
        body=form.cleaned_data["body"],
    )
    messages.success(request, "Comment added.")
    return redirect("news_detail", post_id=post_id)


@login_required
def profile(request):
    profile, _ = UserProfile.objects.get_or_create(user=request.user)
    form = ProfileForm(instance=request.user)
    preferences_form = EmailPreferencesForm(instance=profile, user=request.user)
    if request.method == "POST":
        if "save_email_preferences" in request.POST:
            preferences_form = EmailPreferencesForm(request.POST, instance=profile, user=request.user)
            if preferences_form.is_valid():
                preferences_form.save()
                messages.success(request, "Email preferences updated.")
                return redirect("profile")
        else:
            form = ProfileForm(request.POST, request.FILES, instance=request.user)
            if form.is_valid():
                picture = form.cleaned_data.get("picture")
                if picture:
                    picture.seek(0)
                    image = Image.open(picture).convert("RGBA")
                    image.thumbnail((256, 256))
                    output = io.BytesIO()
                    image.save(output, format="PNG")
                    profile.picture = output.getvalue()
                    profile.save(update_fields=["picture"])
                form.save()
                messages.success(request, "Profile updated.")
                return redirect("profile")
    return render(request, "tracker/profile.html", {
        "form": form,
        "profile": profile,
        "preferences_form": preferences_form,
    })


@require_GET
def profile_picture(request, user_id):
    profile = UserProfile.objects.filter(user_id=user_id).first()
    if not profile or not profile.picture:
        return redirect("/static/tracker/default-avatar.svg")
    return HttpResponse(bytes(profile.picture), content_type="image/png")


@require_GET
def releases(request):
    active_platform = request.GET.get("platform", "modrinth").lower()
    if active_platform not in {"modrinth", "curseforge"}:
        active_platform = "modrinth"
    if active_platform == "curseforge":
        versions, available = get_curseforge_releases()

        def release_number_key(value):
            value = str(value or "").strip()
            return (value[1:] if value[:1].lower() == "v" else value).casefold()

        site_records = list(ReleaseSiteSettings.objects.all())
        settings_by_modrinth_id = {record.modrinth_version_id: record for record in site_records}
        settings_by_curseforge_id = {
            str(file_id): record
            for record in site_records
            for file_id in (record.curseforge_file_ids or [])
        }
        modrinth_versions, _ = get_releases()
        modrinth_by_number = {}
        modrinth_by_number_and_loader = {}
        modrinth_ids = set()
        for item in modrinth_versions:
            item_id = str(item.get("id") or "")
            if item_id:
                modrinth_ids.add(item_id)
                number_key = release_number_key(item.get("number"))
                modrinth_by_number.setdefault(number_key, item_id)
                for loader in item.get("loaders", []):
                    modrinth_by_number_and_loader.setdefault((number_key, str(loader).casefold()), item_id)
        featured_curseforge_ids = set(
            CurseForgeFeaturedRelease.objects.filter(is_featured=True).values_list("file_id", flat=True)
        )
        for version in versions:
            record = settings_by_curseforge_id.get(str(version.get("id")))
            matching_id = record.modrinth_version_id if record else ""
            if not matching_id:
                number_key = release_number_key(version.get("number"))
                matching_id = next((
                    modrinth_by_number_and_loader.get((number_key, str(loader).casefold()))
                    for loader in version.get("loaders", [])
                    if modrinth_by_number_and_loader.get((number_key, str(loader).casefold()))
                ), "") or modrinth_by_number.get(number_key, "")
            if matching_id not in modrinth_ids:
                matching_id = ""
            site_record = record or settings_by_modrinth_id.get(matching_id)
            version["site_modrinth_version_id"] = matching_id
            version["is_featured"] = (
                bool(site_record and site_record.is_featured)
                if matching_id
                else str(version.get("id")) in featured_curseforge_ids
            )
    else:
        versions, available = get_releases()
        site_settings = {
            row.modrinth_version_id: row
            for row in ReleaseSiteSettings.objects.filter(
                modrinth_version_id__in=[item.get("id") for item in versions if item.get("id")]
            )
        }
        for version in versions:
            record = site_settings.get(version.get("id"))
            version["site_modrinth_version_id"] = version.get("id", "")
            version["is_featured"] = bool(record and record.is_featured)
    loaders = sorted({loader for item in versions for loader in item["loaders"]})
    game_versions = sorted({game for item in versions for game in item["game_versions"]}, reverse=True)

    def mod_version_key(version_number):
        mod_number = str(version_number or "").split("+", 1)[0].strip()
        mod_number = mod_number.lstrip("vV")
        return f"v{mod_number}" if mod_number else ""

    mod_versions = list(dict.fromkeys(
        key for item in versions if (key := mod_version_key(item["number"]))
    ))
    selected_loaders = set(request.GET.getlist("loader")) & set(loaders)
    selected_games = set(request.GET.getlist("version")) & set(game_versions)
    selected_mod_versions = set(request.GET.getlist("mod_version")) & set(mod_versions)
    selected_channels = set(request.GET.getlist("channel")) & {"alpha", "beta", "release"}
    search_query = request.GET.get("q", "").strip()[:100]
    if selected_loaders:
        versions = [item for item in versions if selected_loaders.intersection(item["loaders"])]
    if selected_games:
        versions = [item for item in versions if selected_games.intersection(item["game_versions"])]
    if selected_mod_versions:
        versions = [item for item in versions if mod_version_key(item["number"]) in selected_mod_versions]
    if selected_channels:
        versions = [item for item in versions if item["type"] in selected_channels]
    if search_query:
        query = search_query.casefold()
        versions = [
            item for item in versions
            if query in " ".join((
                item["name"], item["number"], item["changelog"], item["type"],
                *item["loaders"], *item["game_versions"],
            )).casefold()
        ]
    try:
        per_page = max(1, min(100, int(request.GET.get("per_page", 10))))
    except (ValueError, TypeError):
        per_page = 10
    paginator = Paginator(versions, per_page)
    page = paginator.get_page(request.GET.get("page"))
    if active_platform == "curseforge" and page.object_list:
        missing_downloads = [version for version in page.object_list if not version.get("download_url")]
        if missing_downloads:
            with ThreadPoolExecutor(max_workers=min(8, len(missing_downloads))) as pool:
                download_urls = pool.map(
                    lambda version: get_curseforge_file_download_url(version["project_id"], version["id"]),
                    missing_downloads,
                )
                for version, download_url in zip(missing_downloads, download_urls):
                    version["download_url"] = download_url
        with ThreadPoolExecutor(max_workers=min(8, len(page.object_list))) as pool:
            changelogs = pool.map(
                lambda version: get_curseforge_release_changelog(version["project_id"], version["id"]),
                page.object_list,
            )
            for version, changelog in zip(page.object_list, changelogs):
                version["changelog"] = changelog
    params = request.GET.copy()
    params.pop("page", None)
    params["per_page"] = str(per_page)
    def page_link(number):
        query = params.copy()
        query["page"] = str(number)
        return "?" + query.urlencode()
    page_links = [
        {"number": number, "url": page_link(number) if number != paginator.ELLIPSIS else ""}
        for number in paginator.get_elided_page_range(page.number)
    ]
    return render(request, "tracker/releases.html", {
        "versions": page.object_list, "available": available, "page": page,
        "page_links": page_links, "previous_url": page_link(page.previous_page_number()) if page.has_previous() else "",
        "next_url": page_link(page.next_page_number()) if page.has_next() else "",
        "loaders": loaders, "game_versions": game_versions, "mod_versions": mod_versions,
        "selected_loaders": selected_loaders, "selected_games": selected_games,
        "selected_mod_versions": selected_mod_versions, "selected_channels": selected_channels,
        "per_page": per_page,
        "search_query": search_query,
        "active_platform": active_platform,
        "platform_name": "CurseForge" if active_platform == "curseforge" else "Modrinth",
    })


@user_passes_test(is_admin)
@require_POST
def feature_release(request, version_id):
    platform = request.POST.get("platform", "modrinth").lower()
    platform = "curseforge" if platform == "curseforge" else "modrinth"
    versions, _ = get_releases()
    version = next((item for item in versions if item.get("id") == version_id), None)
    if version is None:
        messages.error(request, "That release could not be found on Modrinth.")
        return redirect(reverse("releases") + f"?platform={platform}")
    record, _ = ReleaseSiteSettings.objects.get_or_create(modrinth_version_id=version_id)
    record.is_featured = not record.is_featured
    record.save(update_fields=["is_featured", "updated_at"])
    state = "featured on the site" if record.is_featured else "removed from the homepage features"
    messages.success(request, f"{version['name']} is now {state}. Modrinth and CurseForge were not changed.")
    return redirect(reverse("releases") + f"?platform={platform}")


@user_passes_test(is_admin)
@require_POST
def feature_curseforge_release(request, file_id):
    releases, _ = get_curseforge_releases()
    version = next((item for item in releases if str(item.get("id")) == str(file_id)), None)
    if version is None:
        messages.error(request, "That CurseForge file could not be found.")
        return redirect(reverse("releases") + "?platform=curseforge")
    record, _ = CurseForgeFeaturedRelease.objects.get_or_create(
        file_id=str(file_id),
        defaults={"project_id": str(version.get("project_id") or "")},
    )
    record.is_featured = not record.is_featured
    record.project_id = str(version.get("project_id") or record.project_id)
    record.save(update_fields=["is_featured", "project_id", "updated_at"])
    state = "featured on the site" if record.is_featured else "removed from the homepage features"
    messages.success(request, f"{version['name']} is now {state}. CurseForge was not changed.")
    return redirect(reverse("releases") + "?platform=curseforge")


@user_passes_test(is_admin)
def edit_release(request, version_id):
    versions, available = get_releases()
    version = next((item for item in versions if item.get("id") == version_id), None)
    if version is None:
        messages.error(request, "That release could not be found on Modrinth.")
        return redirect("releases")

    game_choices, loader_choices = release_choices()
    game_choices = list(dict.fromkeys([*game_choices, *version.get("game_versions", [])]))
    loader_choices = list(dict.fromkeys([*loader_choices, *version.get("loaders", [])]))
    if not loader_choices:
        loader_choices = ["fabric", "forge", "neoforge", "quilt"]
    initial = {
        "name": version.get("name", ""),
        "version_number": version.get("number", ""),
        "version_type": version.get("type", "release"),
        "game_versions": version.get("game_versions", []),
        "loaders": version.get("loaders", []),
        "changelog": version.get("changelog", ""),
    }
    form = ModrinthReleaseEditForm(
        request.POST or None,
        initial=initial,
        game_versions=game_choices,
        loaders=loader_choices,
    )
    if request.method == "POST" and form.is_valid():
        if not getattr(settings, "MODRINTH_TOKEN", ""):
            messages.error(request, "MODRINTH_TOKEN is missing, so this edit was not applied to either platform.")
        elif not curseforge_is_configured():
            messages.error(request, "CurseForge is not configured, so this edit was not applied. Set CURSEFORGE_TOKEN and CURSEFORGE_PROJECT_ID first.")
        else:
            values = form.cleaned_data
            updated = {
                "name": values["name"],
                "version_number": values["version_number"],
                "version_type": values["version_type"],
                "game_versions": values["game_versions"],
                "loaders": values["loaders"],
                "changelog": values["changelog"],
                "environment": version.get("environment", "client_and_server"),
            }
            record = ReleaseSiteSettings.objects.filter(modrinth_version_id=version_id).first()
            file_ids = [int(value) for value in ((record.curseforge_file_ids if record else []) or []) if str(value).isdigit()]
            updated_file_ids = []
            try:
                if not file_ids:
                    file_ids = find_release_file_ids(version)
                if not file_ids:
                    raise ValueError(
                        "No matching CurseForge file was found for this Modrinth version. No platform was changed. "
                        "Check the CurseForge API key/project configuration or the release display name."
                    )
                for index, file_id in enumerate(file_ids):
                    update_curseforge_release_file(
                        file_id,
                        updated,
                        include_game_versions=(index == 0),
                    )
                    updated_file_ids.append(file_id)
            except (ValueError, OSError, urllib.error.URLError, KeyError, TypeError) as exc:
                if updated_file_ids:
                    record, _ = ReleaseSiteSettings.objects.get_or_create(modrinth_version_id=version_id)
                    record.curseforge_file_ids = file_ids
                    record.save(update_fields=["curseforge_file_ids", "updated_at"])
                    messages.warning(
                        request,
                        f"CurseForge updated {len(updated_file_ids)} file(s), then failed. Modrinth was left unchanged; review the CurseForge files before retrying: {exc}",
                    )
                else:
                    messages.error(request, f"CurseForge could not apply this edit, so Modrinth was left unchanged: {exc}")
            else:
                record, _ = ReleaseSiteSettings.objects.get_or_create(modrinth_version_id=version_id)
                record.curseforge_file_ids = file_ids
                record.save(update_fields=["curseforge_file_ids", "updated_at"])
                try:
                    update_modrinth_release(version_id, {
                        key: updated[key] for key in (
                            "name", "version_number", "version_type", "game_versions", "loaders", "changelog"
                        )
                    })
                except (ValueError, OSError, urllib.error.URLError, KeyError, TypeError) as exc:
                    messages.error(
                        request,
                        f"CurseForge was updated, but Modrinth rejected the edit. Review the release on both platforms: {exc}",
                    )
                else:
                    messages.success(request, "Release details were updated on Modrinth and CurseForge.")
                    return redirect("releases")

    return render(request, "tracker/edit_release.html", {
        "form": form,
        "version": version,
        "available": available,
    })


@user_passes_test(is_admin)
def create_modrinth_release(request):
    games, loaders = release_choices()
    form = ModrinthReleaseForm(request.POST or None, request.FILES or None, game_versions=games, loaders=loaders)
    if request.method == "POST" and form.is_valid():
        values = form.cleaned_data
        files = values["files"]
        if not curseforge_is_configured():
            messages.error(request, "Add CURSEFORGE_TOKEN and CURSEFORGE_PROJECT_ID to the server environment before publishing to both platforms.")
            return render(request, "tracker/create_modrinth_release.html", {"form": form, "choices_available": bool(games and loaders), "mod_name": settings.MODRINTH_DISPLAY_NAME})
        payload = {key: values[key] for key in ("version_number", "version_type", "changelog",
                   "environment", "loaders", "game_versions")}
        payload.update(name=values.get("name") or f"{settings.MODRINTH_DISPLAY_NAME} {values['version_number']}", featured=False, status="listed")
        payload["dependencies"] = values.get("dependencies") or []
        payload["file_types"] = {f"file_{int(k) - 1}": v for k, v in (values.get("file_types") or {}).items()}
        try:
            result = publish_release(payload, files, 1)
        except ValueError as exc:
            messages.error(request, str(exc) if str(exc).startswith(("Set MODRINTH_TOKEN", "Modrinth rejected")) else "Invalid response from Modrinth.")
        except (OSError, urllib.error.URLError, KeyError):
            messages.error(request, "Could not create the Modrinth version. Check the server configuration and Modrinth response before retrying.")
        else:
            release_id = result.get("id") if isinstance(result, dict) else None
            record = None
            if release_id:
                record, _ = ReleaseSiteSettings.objects.get_or_create(modrinth_version_id=str(release_id))
            try:
                curseforge_files = publish_curseforge_release(payload, files, 1)
            except (ValueError, OSError, urllib.error.URLError, KeyError, TypeError) as exc:
                # The Modrinth version already exists; make the partial result explicit.
                messages.warning(request, f"Modrinth version created, but the CurseForge submission failed: {exc}")
            else:
                if record:
                    record.curseforge_file_ids = [int(item["id"]) for item in curseforge_files if item.get("id")]
                    record.save(update_fields=["curseforge_file_ids", "updated_at"])
                messages.success(request, f"Version created on Modrinth and submitted to CurseForge for review ({len(curseforge_files)} file{'s' if len(curseforge_files) != 1 else ''}). CurseForge will publish it automatically after approval.")
            return redirect("releases")
    return render(request, "tracker/create_modrinth_release.html", {"form": form, "choices_available": bool(games and loaders), "mod_name": settings.MODRINTH_DISPLAY_NAME})


@require_POST
def markdown_preview(request):
    source = request.POST.get("markdown", "")
    if len(source) > 10000:
        return HttpResponseBadRequest("Markdown preview is limited to 10,000 characters.")
    return JsonResponse({"html": str(render_markdown(source))})


@user_passes_test(is_admin)
@require_POST
def create_news_post(request):
    uploads = request.FILES.getlist("files")
    upload_error = validate_uploads(uploads)
    if upload_error:
        messages.error(request, upload_error)
        return redirect("news")
    form = NewsPostForm(request.POST)
    if form.is_valid():
        with transaction.atomic():
            post = form.save(commit=False)
            post.author = request.user
            post.save()
            save_attachments(NewsAttachment, "news_post", post, uploads)
        send_community_update_emails(
            request,
            subject=f"News & Updates: {post.title}",
            heading=post.title,
            details=post.summary or post.body[:4000],
            target_url=reverse("news_detail", args=[post.pk]),
            preference_field="email_news_updates",
        )
        messages.success(request, "News update published.")
    else:
        for errors in form.errors.values():
            for error in errors:
                messages.error(request, error)
    return redirect("news")


def wiki_navigation():
    guides = []
    for page in WikiPage.objects.filter(is_published=True):
        description = wiki_summary(page)
        guides.append({"page": page, "description": description})
    return guides


def wiki_summary(page):
    return page.summary or GUIDE_DESCRIPTIONS.get(page.slug) or f"Explore {page.title} in the MoreOres+ Wiki."


def wiki(request):
    return render(request, "tracker/wiki_overview.html", {
        "guides": wiki_navigation(),
        "canonical_url": f"{settings.SITE_URL}{reverse('wiki')}",
    })


def wiki_detail(request, slug):
    if slug in LEGACY_WIKI_SLUGS:
        target = get_object_or_404(WikiPage, slug=LEGACY_WIKI_SLUGS[slug], is_published=True)
        return redirect("wiki_detail", slug=target.slug, permanent=True)
    page = get_object_or_404(WikiPage, slug=slug, is_published=True)
    guides = wiki_navigation()
    description = wiki_summary(page)
    return render(request, "tracker/wiki_detail.html", {
        "page": page,
        "guides": guides,
        "description": description,
        "canonical_url": f"{settings.SITE_URL}{reverse('wiki_detail', args=[page.slug])}",
    })


def report_edit_errors(request, form):
    for errors in form.errors.values():
        for error in errors:
            messages.error(request, error)


@user_passes_test(is_admin)
@require_POST
def edit_issue(request, public_id):
    with transaction.atomic():
        issue = get_object_or_404(Issue.objects.select_for_update(), public_id=public_id)
        old_version, old_loader = issue.version, issue.loader
        form = IssueEditForm(request.POST, instance=issue)
        if not form.is_valid():
            report_edit_errors(request, form)
            return redirect("issue_detail", public_id=public_id)
        issue = form.save(commit=False)
        if (issue.version, issue.loader) != (old_version, old_loader):
            sequence, _ = TicketSequence.objects.select_for_update().get_or_create(loader=issue.loader, version=issue.version)
            sequence.last_number += 1
            sequence.save(update_fields=["last_number"])
            IssueAlias.objects.create(public_id=public_id, issue=issue)
            issue.number = sequence.last_number
            prefix = MOD_LOADER_PREFIXES[issue.loader]
            issue.public_id = f"{prefix}-{issue.version}-{issue.number}"
        issue.save()
    messages.success(request, "Issue updated.")
    return redirect("issue_detail", public_id=issue.public_id)


@user_passes_test(is_admin)
@require_POST
def edit_poll(request, poll_id):
    poll = get_object_or_404(FeaturePoll, pk=poll_id)
    form = PollTitleForm(request.POST, instance=poll)
    if form.is_valid():
        form.save()
        messages.success(request, "Poll name updated.")
    else:
        report_edit_errors(request, form)
    return redirect(reverse("polls") + f"#poll-{poll.pk}")


@user_passes_test(is_admin)
@require_POST
def edit_suggestion(request, suggestion_id):
    suggestion = get_object_or_404(FeatureSuggestion, pk=suggestion_id)
    form = SuggestionTitleForm(request.POST, instance=suggestion)
    if form.is_valid():
        form.save()
        messages.success(request, "Suggestion name updated.")
    else:
        report_edit_errors(request, form)
    return redirect("suggestion_detail", suggestion_id=suggestion.pk)


@user_passes_test(is_admin)
@require_POST
def edit_wiki(request, page_id):
    page = get_object_or_404(WikiPage, pk=page_id, is_published=True)
    form = WikiEditForm(request.POST, instance=page)
    if form.is_valid():
        form.save()
        messages.success(request, "Wiki page updated.")
    else:
        report_edit_errors(request, form)
    return redirect("wiki_detail", slug=page.slug)


def ads_txt(request):
    from django.http import HttpResponse
    return HttpResponse("google.com, pub-3962401365591781, DIRECT, f08c47fec0942fa0\n", content_type="text/plain")


def privacy_policy(request):
    return render(request, "tracker/privacy_policy.html")


@cache_control(public=True, s_maxage=300, stale_while_revalidate=60)
@require_GET
def api_notifications(request):
    def json_response(data, status=200):
        response = JsonResponse(data, status=status)
        if status != 200:
            response["Cache-Control"] = "no-store"
        return response

    raw_limit = request.GET.get("limit", "50")
    try:
        limit = int(raw_limit)
    except (TypeError, ValueError):
        return json_response({"error": "limit must be an integer."}, status=400)
    limit = min(max(limit, 1), 100)

    published = CommunityNotification.objects.filter(published_at__lte=timezone.now())
    raw_cursor = request.GET.get("after_id")
    if raw_cursor is None:
        cursor = published.order_by("-id").values_list("id", flat=True).first() or 0
        return json_response({"items": [], "next_cursor": cursor, "has_more": False})

    try:
        cursor = int(raw_cursor)
    except (TypeError, ValueError):
        return json_response({"error": "after_id must be a non-negative integer."}, status=400)
    if cursor < 0:
        return json_response({"error": "after_id must be a non-negative integer."}, status=400)

    records = list(published.filter(id__gt=cursor).order_by("id")[:limit + 1])
    has_more = len(records) > limit
    records = records[:limit]
    items = [{
        "id": record.pk,
        "type": record.source_type,
        "title": record.title,
        "summary": record.summary,
        "priority": record.priority,
        "url": f"{settings.SITE_URL.rstrip('/')}{record.target_path}",
        "published_at": record.published_at.isoformat().replace("+00:00", "Z"),
    } for record in records]
    next_cursor = records[-1].pk if records else cursor
    return json_response({"items": items, "next_cursor": next_cursor, "has_more": has_more})

