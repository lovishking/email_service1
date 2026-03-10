from django import forms
from .models import SentEmail, EmailReply


class ComposeEmailForm(forms.ModelForm):
    class Meta:
        model = SentEmail
        fields = ["recipient", "subject", "body"]
        widgets = {
            "recipient": forms.EmailInput(attrs={"class": "form-control", "placeholder": "recipient@example.com"}),
            "subject": forms.TextInput(attrs={"class": "form-control", "placeholder": "Subject"}),
            "body": forms.Textarea(attrs={"class": "form-control", "rows": 8, "placeholder": "Write your message…"}),
        }


class LogReplyForm(forms.ModelForm):
    """Manually log a reply received for a sent email."""

    class Meta:
        model = EmailReply
        fields = ["replier_email", "replier_name", "subject", "body"]
        widgets = {
            "replier_email": forms.EmailInput(attrs={"class": "form-control"}),
            "replier_name": forms.TextInput(attrs={"class": "form-control", "placeholder": "Name (optional)"}),
            "subject": forms.TextInput(attrs={"class": "form-control"}),
            "body": forms.Textarea(attrs={"class": "form-control", "rows": 5}),
        }
