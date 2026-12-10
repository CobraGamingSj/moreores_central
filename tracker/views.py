import json
import os
from pathlib import Path
import secrets
import xml.etree.ElementTree as ET
import urllib.request

from django.contrib import messages
from django.contrib.auth import get_user_model, login
from django.contrib.auth.decorators import login_required, user_passes_test
from django.contrib.auth.views import LoginView, LogoutView
from django.conf import settings
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.http import FileResponse, Http404, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_POST

from .forms import CommentForm, FeatureSuggestionForm, IssueForm, NewsPostForm, PollForm, SignupForm
from .models import Attachment, Comment, CommentAttachment, FeaturePoll, FeatureSuggestion, Issue, NewsPost, PollOption, PollVote, SiteState, SuggestionAttachment, SuggestionComment, SuggestionCommentAttachment, TicketSequence, WikiPage

ALLOWED_FILE_TYPES = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".txt", ".log", ".zip"}
MAX_FILE_BYTES = 10 * 1024 * 1024
MAX_FILE_COUNT = 5
SITEMAP_NAMESPACE = "http://www.sitemaps.org/schemas/sitemap/0.9"


def validate_uploads(uploads):
    if len(uploads) > MAX_FILE_COUNT:
        return "You can attach up to five files at a time."
    for uploaded in uploads:
        suffix = Path(uploaded.name).suffix.lower()
        if suffix not in ALLOWED_FILE_TYPES:
            return f"{uploaded.name}: use an image, text, log, or zip file."
        if uploaded.size > MAX_FILE_BYTES:
            return f"{uploaded.name}: each attachment must be 10 MB or smaller."
    return ""


def sitemap(request):
    ET.register_namespace("", SITEMAP_NAMESPACE)
    root = ET.Element(f"{{{SITEMAP_NAMESPACE}}}urlset")
    pages = [
        ("home", [], None),
        ("polls", [], None),
        ("suggestions", [], None),
        ("news", [], None),
        ("wiki", [], None),
        ("privacy_policy", [], None),
    ]
    pages.extend(
        ("issue_detail", [issue.public_id], issue.updated_at)
        for issue in Issue.objects.all()
    )
    pages.extend(
        ("suggestion_detail", [suggestion.pk], suggestion.updated_at)
        for suggestion in FeatureSuggestion.objects.all()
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

def send_tracker_email(subject, message, recipient_list):
    api_key = os.environ.get("BREVO_API_KEY", "").strip()
    sender_email = getattr(settings, "EMAIL_HOST_USER", "").strip()
    print("BREVO CHECK:", bool(api_key), sender_email, recipient_list)
    if not api_key or not sender_email or not recipient_list:
        return
    payload = json.dumps({
        "sender": {"name": "MoreOres+ Issue Tracker", "email": sender_email},
        "to": [{"email": addr} for addr in recipient_list],
        "subject": subject,
        "textContent": message,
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
            print("BREVO RESP:", resp.status, resp.read().decode("utf-8", errors="ignore"))
            resp.read()
    except urllib.error.HTTPError as e:
        print("EMAIL ERROR:", e.code, e.read().decode("utf-8", errors="ignore"))
    except Exception as e:
        print("EMAIL ERROR:", repr(e))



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
        "suggested_versions": ["1.21.6", "1.21.7", "1.21.8", "1.21.9", "1.21.10", "1.21.11", "26.1", "26.2", "26.3"],
    })


def create_issue(request):
    if request.method != "POST":
        return redirect("home")
    form = IssueForm(request.POST)
    uploads = request.FILES.getlist("files")
    upload_error = validate_uploads(uploads)
    if upload_error:
        messages.error(request, upload_error)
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
        )

    messages.success(request, f"Issue {issue.public_id} was created.")
    return redirect("issue_detail", public_id=issue.public_id)


def issue_detail(request, public_id):
    issue = get_object_or_404(Issue.objects.prefetch_related("attachments", "comments__attachments"), public_id=public_id)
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
        if issue.created_by and getattr(issue.created_by, "email", "") and issue.created_by != author:
            recipients.add(issue.created_by.email)
        if settings.EMAIL_HOST_USER and (not author or author.email != settings.EMAIL_HOST_USER):
            recipients.add(settings.EMAIL_HOST_USER)

        if recipients:
            issue_url = request.build_absolute_uri(f"/issues/{issue.public_id}/")
            send_tracker_email(
                subject=f"[{issue.public_id}] New Comment: {issue.title}",
                message=(
                    f"{author_name} commented on ticket {issue.public_id} ({issue.title}):\n\n"
                    f"\"{comment_body}\"\n\n"
                    f"View and reply here:\n{issue_url}\n\n"
                    f"— MoreOres+ Issue Tracker"
                ),
                recipient_list=list(recipients),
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
    if issue.created_by and getattr(issue.created_by, "email", "") and issue.created_by != request.user:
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
    messages.success(request, "Feature suggestion posted.")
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
    queryset = FeaturePoll.objects.prefetch_related("options__votes")
    if not request.user.is_staff:
        queryset = queryset.filter(is_active=True)
    poll_entries = []
    for poll in queryset:
        options = list(poll.options.all())
        total_votes = sum(option.votes.count() for option in options)
        poll_entries.append({
            "poll": poll,
            "total_votes": total_votes,
            "options": [{
                "option": option,
                "votes": option.votes.count(),
                "percent": round(option.votes.count() * 100 / total_votes) if total_votes else 0,
            } for option in options],
        })
    user_vote = PollVote.objects.select_related("poll", "option").filter(user=request.user).first() if request.user.is_authenticated else None
    return render(request, "tracker/polls.html", {
        "poll_entries": poll_entries,
        "user_vote": user_vote,
        "poll_form": PollForm(),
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
    with transaction.atomic():
        SiteState.objects.select_for_update().get(pk=1)
        active_count = FeaturePoll.objects.filter(is_active=True).count()
        if active_count >= 4:
            messages.error(request, "There can be at most four active polls. Close a poll before creating another.")
            return redirect("polls")
        poll = form.save(commit=False)
        poll.created_by = request.user
        poll.save()
        for position, label in enumerate(form.cleaned_data["options"]):
            PollOption.objects.create(poll=poll, label=label, position=position)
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


def news(request):
    return render(request, "tracker/news.html", {
        "posts": NewsPost.objects.select_related("author").all(),
        "news_form": NewsPostForm(),
    })


@user_passes_test(is_admin)
@require_POST
def create_news_post(request):
    form = NewsPostForm(request.POST)
    if form.is_valid():
        post = form.save(commit=False)
        post.author = request.user
        post.save()
        messages.success(request, "News update published.")
    else:
        for errors in form.errors.values():
            for error in errors:
                messages.error(request, error)
    return redirect("news")


def wiki(request):
    return render(request, "tracker/wiki.html", {"pages": WikiPage.objects.all()})


def ads_txt(request):
    from django.http import HttpResponse
    return HttpResponse("google.com, pub-3962401365591781, DIRECT, f08c47fec0942fa0\n", content_type="text/plain")


def privacy_policy(request):
    return render(request, "tracker/privacy_policy.html")

