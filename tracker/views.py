from pathlib import Path
import secrets

from django.contrib import messages
from django.contrib.auth import get_user_model, login
from django.contrib.auth.decorators import user_passes_test
from django.contrib.auth.views import LoginView, LogoutView
from django.conf import settings
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST
from django.core.mail import send_mail

from .forms import CommentForm, IssueForm, SignupForm
from .models import Attachment, Comment, Issue, SiteState, TicketSequence

import json
import os
import urllib.request

def send_tracker_email(subject, message, recipient_list):
    api_key = os.environ.get("BREVO_API_KEY", "")
    sender_email = getattr(settings, "EMAIL_HOST_USER", "")
    if not api_key or not sender_email or not recipient_list:
        return
    payload = json.dumps({
        "sender": {"name": "MoreOres+ Issue Tracker", "email": sender_email},
        "to": [{"email": addr} for addr in recipient_list],
        "subject": subject,
        "textContent": message,
    }).encode("utf-8")
    req = urllib.request.Request(
        "https://brevo.com",
        data=payload,
        headers={
            "accept": "application/json",
            "api-key": api_key,
            "content-type": "application/json",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=8) as resp:
            resp.read()
    except Exception as e:
        print("EMAIL ERROR:", repr(e))


ALLOWED_FILE_TYPES = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".txt", ".log", ".zip"}
MAX_FILE_BYTES = 10 * 1024 * 1024
MAX_FILE_COUNT = 5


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
        with transaction.atomic():
            state = SiteState.objects.select_for_update().get(pk=1)
            is_first_account = not state.admin_bootstrapped and not get_user_model().objects.exists()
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
            user = form.save(commit=False)
            if is_first_account:
                user.is_staff = True
                user.is_superuser = True
            user.save()
            if is_first_account:
                state.admin_bootstrapped = True
                state.save(update_fields=["admin_bootstrapped"])
        login(request, user)
        if is_first_account:
            messages.success(request, "Your account is the tracker administrator.")
        else:
            messages.success(request, "Your account has been created.")
        return redirect("home")
    state = SiteState.objects.get(pk=1)
    is_first_account = not state.admin_bootstrapped and not get_user_model().objects.exists()
    return render(request, "registration/signup.html", {
        "form": form,
        "is_first_account": is_first_account,
        "debug": settings.DEBUG,
    })


@require_POST
def guest_mode(request):
    request.session["guest_mode"] = True
    messages.info(request, "Continuing as a guest. You can still report and comment on issues.")
    return redirect("home")


def home(request):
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
        "suggested_versions": ["1.21.6", "1.21.7", "1.21.8", "1.21.9", "1.21.10", "26.1", "26.2", "26.3"],
    })


def create_issue(request):
    if request.method != "POST":
        return redirect("home")
    form = IssueForm(request.POST)
    uploads = request.FILES.getlist("files")
    if len(uploads) > MAX_FILE_COUNT:
        messages.error(request, "You can attach up to five files to one issue.")
        return redirect("home")
    for uploaded in uploads:
        suffix = Path(uploaded.name).suffix.lower()
        if suffix not in ALLOWED_FILE_TYPES:
            messages.error(request, f"{uploaded.name}: use an image, text, log, or zip file.")
            return redirect("home")
        if uploaded.size > MAX_FILE_BYTES:
            messages.error(request, f"{uploaded.name}: each attachment must be 10 MB or smaller.")
            return redirect("home")
    if not form.is_valid():
        for errors in form.errors.values():
            for error in errors:
                messages.error(request, error)
        return redirect("home")

    with transaction.atomic():
        issue = form.save(commit=False)
        sequence, _ = TicketSequence.objects.select_for_update().get_or_create(loader=issue.loader, version=issue.version)
        sequence.last_number += 1
        sequence.save(update_fields=["last_number"])
        prefix = "FAB" if issue.loader == "fabric" else "NEO"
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

    if request.user.is_authenticated and getattr(request.user, "email", ""):
        try:
            issue_url = request.build_absolute_uri(f"/issues/{issue.public_id}/")
            send_mail(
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
                from_email=settings.DEFAULT_FROM_EMAIL,
                recipient_list=[request.user.email],
                fail_silently=True,
            )
        except Exception:
            pass

    messages.success(request, f"Issue {issue.public_id} was created.")
    return redirect("issue_detail", public_id=issue.public_id)

def issue_detail(request, public_id):
    issue = get_object_or_404(Issue.objects.prefetch_related("attachments", "comments"), public_id=public_id)
    return render(request, "tracker/detail.html", {"issue": issue, "comment_form": CommentForm()})


@require_POST
def add_comment(request, public_id):
    issue = get_object_or_404(Issue, public_id=public_id)
    form = CommentForm(request.POST)
    if form.is_valid():
        if request.user.is_authenticated:
            author = request.user
            author_name = request.user.username
        else:
            author = None
            author_name = form.cleaned_data["guest_name"].strip() or "Guest"
        comment_body = form.cleaned_data["body"]
        Comment.objects.create(issue=issue, author=author, author_name=author_name[:80], body=comment_body)
        issue.save(update_fields=["updated_at"])

        # Build list of people to notify (ticket creator + admin), skipping whoever just posted the comment
        recipients = set()
        if issue.created_by and getattr(issue.created_by, "email", "") and issue.created_by != author:
            recipients.add(issue.created_by.email)
        if settings.EMAIL_HOST_USER and (not author or author.email != settings.EMAIL_HOST_USER):
            recipients.add(settings.EMAIL_HOST_USER)

        if recipients:
            try:
                issue_url = request.build_absolute_uri(f"/issues/{issue.public_id}/")
                send_mail(
                    subject=f"[{issue.public_id}] New Comment: {issue.title}",
                    message=(
                        f"{author_name} commented on ticket {issue.public_id} ({issue.title}):\n\n"
                        f"\"{comment_body}\"\n\n"
                        f"View and reply here:\n{issue_url}\n\n"
                        f"— MoreOres+ Issue Tracker"
                    ),
                    from_email=settings.DEFAULT_FROM_EMAIL,
                    recipient_list=list(recipients),
                    fail_silently=False,
                )
            except Exception as e: 
                print("EMAIL ERROR:", repr(e))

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
    if issue.created_by and getattr(issue.created_by, "email", "") and issue.created_by != request.user:
        try:
            issue_url = request.build_absolute_uri(f"/issues/{issue.public_id}/")
            send_mail(
                subject=f"[{issue.public_id}] Status Updated ({status_label}): {issue.title}",
                message=(
                    f"Hi {issue.created_by.username},\n\n"
                    f"The status of your MoreOres+ ticket has been updated to {status_label}.\n\n"
                    f"Ticket ID: {issue.public_id}\n"
                    f"Title: {issue.title}\n"
                    f"New Status: {status_label}\n\n"
                    f"View your ticket here:\n{issue_url}\n\n"
                    f"— MoreOres+ Issue Tracker"
                ),
                from_email=settings.DEFAULT_FROM_EMAIL,
                recipient_list=[issue.created_by.email],
                fail_silently=True,
            )
        except Exception:
            pass

    messages.success(request, f"Issue {issue.public_id} marked {status_label.lower()}.")
    return redirect("issue_detail", public_id=public_id)

def download_attachment(request, attachment_id):
    attachment = get_object_or_404(Attachment.objects.select_related("issue"), pk=attachment_id)
    try:
        file_handle = attachment.file.open("rb")
    except (OSError, ValueError):
        raise Http404
    response = FileResponse(file_handle, as_attachment=True, filename=Path(attachment.original_name).name)
    response["X-Content-Type-Options"] = "nosniff"
    return response
