from django import forms
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth.models import User

from .models import Issue, VERSION_VALIDATOR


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
