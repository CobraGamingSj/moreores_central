from django import forms
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth.models import User

from .models import FeaturePoll, FeatureSuggestion, Issue, NewsPost, VERSION_VALIDATOR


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
            }),
        }


class CommentForm(forms.Form):
    body = forms.CharField(max_length=5000, widget=forms.Textarea(attrs={"rows": 3, "placeholder": "Add a comment…"}))
    guest_name = forms.CharField(max_length=80, required=False, widget=forms.TextInput(attrs={"placeholder": "Name shown with your comment (optional)"}))


class FeatureSuggestionForm(forms.ModelForm):
    class Meta:
        model = FeatureSuggestion
        fields = ("title", "description")
        widgets = {
            "title": forms.TextInput(attrs={"maxlength": 120, "placeholder": "Short feature idea"}),
            "description": forms.Textarea(attrs={"rows": 7, "placeholder": "Explain the feature and how it would help. Markdown is supported."}),
        }


class PollForm(forms.ModelForm):
    options = forms.CharField(
        label="Poll choices",
        help_text="Add 2 to 8 choices, one per line.",
        widget=forms.Textarea(attrs={"rows": 5, "placeholder": "Choice one\nChoice two"}),
    )

    class Meta:
        model = FeaturePoll
        fields = ("title", "description")
        widgets = {
            "title": forms.TextInput(attrs={"maxlength": 180, "placeholder": "What feature should we build next?"}),
            "description": forms.Textarea(attrs={"rows": 3, "placeholder": "Optional context for voters."}),
        }

    def clean_options(self):
        options = [line.strip() for line in self.cleaned_data["options"].splitlines() if line.strip()]
        if not 2 <= len(options) <= 8:
            raise forms.ValidationError("Add between 2 and 8 poll choices.")
        if len({option.casefold() for option in options}) != len(options):
            raise forms.ValidationError("Poll choices must be unique.")
        if any(len(option) > 120 for option in options):
            raise forms.ValidationError("Each poll choice must be 120 characters or fewer.")
        return options


class NewsPostForm(forms.ModelForm):
    class Meta:
        model = NewsPost
        fields = ("title", "body")
        widgets = {
            "title": forms.TextInput(attrs={"maxlength": 180, "placeholder": "Announcement title"}),
            "body": forms.Textarea(attrs={"rows": 8, "placeholder": "Share a development update or announcement. Markdown is supported."}),
        }
