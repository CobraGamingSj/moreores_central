from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth.models import User
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError

from .models import FeaturePoll, FeatureSuggestion, HelpTicket, Issue, NewsPost, UserProfile, WikiPage, VERSION_VALIDATOR


class ReleaseFileInput(forms.ClearableFileInput):
    allow_multiple_selected = True


class ReleaseFilesField(forms.FileField):
    widget = ReleaseFileInput

    def clean(self, data, initial=None):
        clean_one = super().clean
        return [clean_one(item, initial) for item in data] if isinstance(data, (list, tuple)) else ([clean_one(data, initial)] if data else [])


class ModrinthReleaseForm(forms.Form):
    name = forms.CharField(max_length=200, required=False)
    version_number = forms.CharField(max_length=64)
    version_type = forms.ChoiceField(choices=[("release", "Release"), ("beta", "Beta"), ("alpha", "Alpha")])
    game_versions = forms.MultipleChoiceField(choices=(), widget=forms.SelectMultiple(attrs={"data-text-picker": "true"}))
    loaders = forms.MultipleChoiceField(choices=(), widget=forms.SelectMultiple(attrs={"data-text-picker": "true"}))
    changelog = forms.CharField(required=False, widget=forms.Textarea(attrs={"rows": 8, "data-markdown-preview": "true"}))
    environment = forms.ChoiceField(choices=[(v, v.replace("_", " ").title()) for v in (
        "client_and_server", "client_only", "client_only_server_optional", "singleplayer_only",
        "server_only", "server_only_client_optional", "dedicated_server_only", "client_or_server",
        "client_or_server_prefers_both")])
    dependencies = forms.JSONField(required=False, help_text='JSON list, e.g. [{"project_id":"P7dR8mSH","dependency_type":"required"}].')
    file_types = forms.JSONField(required=False, help_text='Optional JSON mapping of file positions to types, e.g. {"2":"sources-jar"}.')
    files = ReleaseFilesField(required=False)

    def __init__(self, *args, game_versions=(), loaders=(), **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["game_versions"].choices = [(v, v) for v in game_versions]
        labels = {"fabric": "Fabric", "forge": "Forge", "neoforge": "NeoForge", "quilt": "Quilt"}
        self.fields["loaders"].choices = [(v, labels.get(v, v)) for v in loaders]

    def clean(self):
        data = super().clean()
        files = data.get("files", [])
        if not files:
            self.add_error("files", "Add a file to publish a version.")
        if len(files) > 8 or any(f.size >= 500 * 1024 * 1024 for f in files):
            self.add_error("files", "Each release file must be smaller than 500 MiB. This form accepts up to 8 files.")
        if any(not f.name.lower().endswith((".jar", ".zip", ".mrpack", ".litemod")) for f in files):
            self.add_error("files", "Use JAR, ZIP, MRPACK or LITEMOD files.")
        types = data.get("file_types")
        allowed = {"required-resource-pack", "optional-resource-pack", "sources-jar", "dev-jar", "javadoc-jar", "unknown", "signature"}
        if types is not None and (not isinstance(types, dict) or any(
            not str(k).isdigit() or not 1 <= int(k) <= len(files) or v not in allowed for k, v in types.items()
        )):
            self.add_error("file_types", "Use valid file positions and Modrinth file types.")
        deps = data.get("dependencies")
        if deps is not None and (not isinstance(deps, list) or any(
            not isinstance(d, dict) or d.get("dependency_type") not in {"required", "optional", "incompatible", "embedded"}
            or not any(d.get(k) for k in ("project_id", "version_id", "file_name")) for d in deps
        )):
            self.add_error("dependencies", "Enter a list of valid Modrinth dependencies.")
        return data


class ModrinthReleaseEditForm(forms.Form):
    name = forms.CharField(max_length=200)
    version_number = forms.CharField(max_length=64)
    version_type = forms.ChoiceField(choices=[("release", "Release"), ("beta", "Beta"), ("alpha", "Alpha")])
    game_versions = forms.MultipleChoiceField(choices=(), widget=forms.SelectMultiple(attrs={"data-text-picker": "true"}))
    loaders = forms.MultipleChoiceField(choices=(), widget=forms.SelectMultiple(attrs={"data-text-picker": "true"}))
    changelog = forms.CharField(required=False, widget=forms.Textarea(attrs={"rows": 12, "data-markdown-preview": "true"}))

    def __init__(self, *args, game_versions=(), loaders=(), **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["game_versions"].choices = [(v, v) for v in game_versions]
        labels = {"fabric": "Fabric", "forge": "Forge", "neoforge": "NeoForge", "quilt": "Quilt"}
        self.fields["loaders"].choices = [(v, labels.get(v, v)) for v in loaders]

    def clean_name(self):
        return self.cleaned_data["name"].strip()

    def clean_version_number(self):
        return self.cleaned_data["version_number"].strip()


class ProfileForm(forms.ModelForm):
    picture = forms.ImageField(required=False, help_text="Upload a profile picture (up to 2 MB).")

    class Meta:
        model = User
        fields = ("first_name", "last_name")

    def clean_picture(self):
        picture = self.cleaned_data.get("picture")
        if picture and picture.size > 2 * 1024 * 1024:
            raise forms.ValidationError("Picture must be 2 MB or smaller.")
        return picture


class EmailPreferencesForm(forms.ModelForm):
    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        if user is not None and not user.is_staff:
            self.fields.pop("email_suggestion_updates", None)

    class Meta:
        model = UserProfile
        fields = (
            "email_issue_updates",
            "email_poll_updates",
            "email_news_updates",
            "email_suggestion_updates",
        )
        labels = {
            "email_issue_updates": "Issue tracker emails",
            "email_poll_updates": "New feature polls",
            "email_news_updates": "News & Updates posts",
            "email_suggestion_updates": "New feedback and suggestions",
        }
        widgets = {
            "email_issue_updates": forms.CheckboxInput(attrs={"aria-label": "Issue tracker emails"}),
            "email_poll_updates": forms.CheckboxInput(attrs={"aria-label": "New feature poll emails"}),
            "email_news_updates": forms.CheckboxInput(attrs={"aria-label": "News and updates emails"}),
            "email_suggestion_updates": forms.CheckboxInput(attrs={"aria-label": "New feedback and suggestion emails"}),
        }


class SignupForm(UserCreationForm):
    email = forms.EmailField(max_length=254, required=True)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["admin_setup_code"] = forms.CharField(
            required=False,
            widget=forms.PasswordInput(attrs={"autocomplete": "off", "placeholder": "One-time setup code"}),
        )

    class Meta:
        model = User
        fields = ("username", "email", "password1", "password2")

    def clean_username(self):
        username = self.cleaned_data["username"].strip()
        if get_user_model().objects.filter(username__iexact=username).exists():
            raise forms.ValidationError("A user with that username already exists.")
        return username

    def clean_email(self):
        email = self.cleaned_data["email"].strip().lower()
        UserModel = get_user_model()
        if UserModel.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError("An account with this email address already exists.")
        from allauth.account.models import EmailAddress
        if EmailAddress.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError("An account with this email address already exists.")
        return email


class ForgotPasswordForm(forms.Form):
    identifier = forms.CharField(
        label="Username or email address",
        max_length=254,
        widget=forms.TextInput(attrs={"autocomplete": "username", "autocapitalize": "none"}),
    )


class EmailOTPCodeForm(forms.Form):
    otp_code = forms.RegexField(
        label="8-character verification code",
        regex=r"(?i)^[A-HJ-NP-Z2-9]{8}$",
        error_messages={"invalid": "Enter the 8-character code from your email."},
        strip=True,
        max_length=8,
        widget=forms.TextInput(attrs={
            "autocomplete": "one-time-code",
            "autocapitalize": "characters",
            "maxlength": "8",
            "placeholder": "ABCD2345",
            "spellcheck": "false",
        }),
    )

    def clean_otp_code(self):
        return self.cleaned_data["otp_code"].upper()


class PasswordResetOTPForm(EmailOTPCodeForm):
    new_password = forms.CharField(
        label="New password",
        strip=False,
        widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}),
    )
    confirm_password = forms.CharField(
        label="Confirm new password",
        strip=False,
        widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}),
    )

    def clean(self):
        cleaned_data = super().clean()
        new_password = cleaned_data.get("new_password")
        confirm_password = cleaned_data.get("confirm_password")
        if new_password and confirm_password and new_password != confirm_password:
            self.add_error("confirm_password", "The passwords do not match.")
        if new_password:
            try:
                validate_password(new_password)
            except ValidationError as exc:
                self.add_error("new_password", exc)
        return cleaned_data


class IssueForm(forms.ModelForm):
    version = forms.CharField(
        max_length=32,
        validators=[VERSION_VALIDATOR],
        widget=forms.TextInput(attrs={
            "list": "versions",
            "placeholder": "Type a version, e.g. 26.3",
            "autocomplete": "off",
        }),
    )

    class Meta:
        model = Issue
        fields = ("loader", "version", "title", "description")
        widgets = {
            "loader": forms.Select(),
            "title": forms.TextInput(attrs={"maxlength": 120, "placeholder": "Short, specific summary"}),
            "description": forms.Textarea(attrs={
                "rows": 7,
                "placeholder": "What happened? What did you expect? Add steps to reproduce. Markdown is supported.",
                "data-markdown-preview": "true",
            }),
        }


class CommentForm(forms.Form):
    body = forms.CharField(max_length=5000, widget=forms.Textarea(attrs={"rows": 3, "placeholder": "Add a comment… Markdown is supported.", "data-markdown-preview": "true"}))
    guest_name = forms.CharField(max_length=80, required=False, widget=forms.TextInput(attrs={"placeholder": "Name shown with your comment (optional)"}))


class FeatureSuggestionForm(forms.ModelForm):
    class Meta:
        model = FeatureSuggestion
        fields = ("post_type", "title", "description")
        widgets = {
            "post_type": forms.Select(),
            "title": forms.TextInput(attrs={"maxlength": 120, "placeholder": "A clear title for your post"}),
            "description": forms.Textarea(attrs={"rows": 7, "placeholder": "Share feedback about the mod or describe a feature you would like to see. Markdown is supported.", "data-markdown-preview": "true"}),
        }


class HelpTicketForm(forms.ModelForm):
    email = forms.EmailField(
        required=False,
        label="Email for the confirmation",
        widget=forms.EmailInput(attrs={"autocomplete": "email", "placeholder": "you@example.com"}),
    )

    class Meta:
        model = HelpTicket
        fields = ("title", "description")
        widgets = {
            "title": forms.TextInput(attrs={"maxlength": 120, "placeholder": "What do you need help with?"}),
            "description": forms.Textarea(attrs={
                "rows": 7,
                "placeholder": "Describe your question or the help you need. Markdown is supported.",
                "data-markdown-preview": "true",
            }),
        }

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        account_email = (getattr(user, "email", "") or "").strip() if getattr(user, "is_authenticated", False) else ""
        self.fields["email"].initial = account_email
        self.fields["email"].required = not bool(account_email)


class PollForm(forms.ModelForm):
    option_count = forms.IntegerField(min_value=2, max_value=8, initial=2, widget=forms.HiddenInput())

    class Meta:
        model = FeaturePoll
        fields = ("title", "description")
        widgets = {
            "title": forms.TextInput(attrs={"maxlength": 180, "placeholder": "What feature should we build next?"}),
            "description": forms.Textarea(attrs={"rows": 3, "placeholder": "Optional context for voters. Markdown is supported.", "data-markdown-preview": "true"}),
        }


class PollOptionForm(forms.Form):
    label = forms.CharField(
        label="Choice name",
        max_length=120,
        widget=forms.TextInput(attrs={"maxlength": 120, "placeholder": "Choice name"}),
    )
    description = forms.CharField(
        label="Choice description",
        max_length=5000,
        required=False,
        widget=forms.Textarea(attrs={"rows": 4, "placeholder": "Describe this choice. Markdown is supported.", "data-markdown-preview": "true"}),
    )

    def clean_label(self):
        return self.cleaned_data["label"].strip()


class NewsPostForm(forms.ModelForm):
    summary = forms.CharField(
        label="Short description",
        max_length=280,
        widget=forms.Textarea(attrs={"rows": 2, "placeholder": "A short summary shown in the news list and notifications."}),
    )

    class Meta:
        model = NewsPost
        fields = ("title", "summary", "priority", "body")
        widgets = {
            "title": forms.TextInput(attrs={"maxlength": 180, "placeholder": "Announcement title"}),
            "body": forms.Textarea(attrs={"rows": 8, "placeholder": "Share a development update or announcement. Markdown is supported.", "data-markdown-preview": "true"}),
        }


class IssueEditForm(forms.ModelForm):
    class Meta:
        model = Issue
        fields = ("title", "loader", "version")


class PollTitleForm(forms.ModelForm):
    class Meta:
        model = FeaturePoll
        fields = ("title",)


class SuggestionTitleForm(forms.ModelForm):
    class Meta:
        model = FeatureSuggestion
        fields = ("title",)


class WikiEditForm(forms.ModelForm):
    class Meta:
        model = WikiPage
        fields = ("title", "summary", "content")
        widgets = {"content": forms.Textarea(attrs={"rows": 20, "data-markdown-preview": "true"})}
