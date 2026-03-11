import uuid
from django.db import models
from django.conf import settings
from django.core.validators import MinValueValidator, MaxValueValidator


class SMTPConfig(models.Model):
    """Per-user SMTP configuration for sending real emails."""

    ENCRYPTION_CHOICES = [
        ("tls", "TLS (port 587)"),
        ("ssl", "SSL (port 465)"),
        ("none", "None (port 25)"),
    ]

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="smtp_config"
    )
    smtp_host = models.CharField(max_length=255, help_text="e.g. smtp.gmail.com")
    smtp_port = models.PositiveIntegerField(
        default=587,
        validators=[MinValueValidator(1), MaxValueValidator(65535)],
    )
    encryption = models.CharField(max_length=4, choices=ENCRYPTION_CHOICES, default="tls")
    username = models.CharField(max_length=255, help_text="SMTP login username / email")
    password = models.CharField(max_length=255, help_text="SMTP password or app password")
    from_email = models.EmailField(help_text="The From address for outgoing emails")
    # IMAP settings for checking replies
    imap_host = models.CharField(max_length=255, blank=True, help_text="e.g. imap.gmail.com")
    imap_port = models.PositiveIntegerField(
        default=993,
        validators=[MinValueValidator(1), MaxValueValidator(65535)],
    )
    imap_use_ssl = models.BooleanField(default=True)
    last_checked_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "SMTP / IMAP Configuration"
        verbose_name_plural = "SMTP / IMAP Configurations"

    def __str__(self):
        return f"{self.user.username} — {self.smtp_host}"


class SentEmail(models.Model):
    """An email sent through the dashboard."""

    STATUS_CHOICES = [
        ("sent", "Sent"),
        ("failed", "Failed"),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    sender = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="sent_emails"
    )
    recipient = models.EmailField()
    subject = models.CharField(max_length=255)
    body = models.TextField()
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default="sent")
    error_message = models.TextField(blank=True)
    message_id = models.CharField(max_length=255, blank=True, help_text="SMTP Message-ID header for reply matching")
    sent_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-sent_at"]

    def __str__(self):
        return f"To: {self.recipient} — {self.subject}"

    @property
    def reply_count(self):
        return self.replies.count()

    @property
    def has_replies(self):
        return self.replies.exists()


class EmailReply(models.Model):
    """A reply received for a sent email."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    original_email = models.ForeignKey(
        SentEmail, on_delete=models.CASCADE, related_name="replies"
    )
    SOURCE_CHOICES = [
        ("manual", "Manual"),
        ("imap", "Auto-detected"),
    ]

    replier_email = models.EmailField(help_text="Email address of the person who replied")
    replier_name = models.CharField(max_length=255, blank=True)
    subject = models.CharField(max_length=255, blank=True)
    body = models.TextField(blank=True)
    source = models.CharField(max_length=10, choices=SOURCE_CHOICES, default="manual")
    imap_message_id = models.CharField(max_length=255, blank=True, help_text="Message-ID from IMAP to prevent duplicates")
    received_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-received_at"]
        verbose_name_plural = "Email replies"

    def __str__(self):
        return f"Reply from {self.replier_email} on {self.received_at:%Y-%m-%d %H:%M}"
