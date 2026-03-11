from django import forms
from .models import SentEmail, EmailReply, SMTPConfig


class ComposeEmailForm(forms.ModelForm):
    class Meta:
        model = SentEmail
        fields = ["recipient", "subject", "body"]
        widgets = {
            "recipient": forms.EmailInput(attrs={"class": "form-control", "placeholder": "recipient@example.com"}),
            "subject": forms.TextInput(attrs={"class": "form-control", "placeholder": "Subject"}),
            "body": forms.Textarea(attrs={"class": "form-control", "rows": 8, "placeholder": "Write your message…"}),
        }


class SMTPConfigForm(forms.ModelForm):
    password = forms.CharField(
        widget=forms.PasswordInput(attrs={"class": "form-control", "placeholder": "App password or SMTP password"}),
        help_text="For Gmail, use an App Password (not your regular password).",
    )

    class Meta:
        model = SMTPConfig
        fields = [
            "smtp_host", "smtp_port", "encryption", "username", "password", "from_email",
            "imap_host", "imap_port", "imap_use_ssl",
        ]
        widgets = {
            "smtp_host": forms.TextInput(attrs={"class": "form-control", "placeholder": "smtp.gmail.com"}),
            "smtp_port": forms.NumberInput(attrs={"class": "form-control"}),
            "encryption": forms.Select(attrs={"class": "form-control"}),
            "username": forms.TextInput(attrs={"class": "form-control", "placeholder": "you@gmail.com"}),
            "from_email": forms.EmailInput(attrs={"class": "form-control", "placeholder": "you@gmail.com"}),
            "imap_host": forms.TextInput(attrs={"class": "form-control", "placeholder": "imap.gmail.com"}),
            "imap_port": forms.NumberInput(attrs={"class": "form-control"}),
            "imap_use_ssl": forms.CheckboxInput(attrs={"class": "form-check-input"}),
        }
        labels = {
            "imap_host": "IMAP Host",
            "imap_port": "IMAP Port",
            "imap_use_ssl": "IMAP Use SSL",
        }
        help_texts = {
            "imap_host": "e.g. imap.gmail.com — needed to auto-detect replies",
            "imap_port": "Usually 993 for SSL",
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
