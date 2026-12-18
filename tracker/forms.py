from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth.models import User
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError

from .models import FeaturePoll, FeatureSuggestion, Issue, NewsPost, WikiPage, VERSION_VALIDATOR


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
        fields = ("title", "description")
        widgets = {
            "title": forms.TextInput(attrs={"maxlength": 120, "placeholder": "Short feature idea"}),
            "description": forms.Textarea(attrs={"rows": 7, "placeholder": "Explain the feature and how it would help. Markdown is supported.", "data-markdown-preview": "true"}),
        }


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
        widget=forms.Textarea(attrs={"rows": 2, "placeholder": "A short summary shown in game."}),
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
        fields = ("title", "content")
        widgets = {"content": forms.Textarea(attrs={"rows": 20, "data-markdown-preview": "true"})}
