import uuid
from django.db import models
from django.conf import settings


class SentEmail(models.Model):
    """An email sent through the dashboard."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    sender = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="sent_emails"
    )
    recipient = models.EmailField()
    subject = models.CharField(max_length=255)
    body = models.TextField()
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
    replier_email = models.EmailField(help_text="Email address of the person who replied")
    replier_name = models.CharField(max_length=255, blank=True)
    subject = models.CharField(max_length=255, blank=True)
    body = models.TextField(blank=True)
    received_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-received_at"]
        verbose_name_plural = "Email replies"

    def __str__(self):
        return f"Reply from {self.replier_email} on {self.received_at:%Y-%m-%d %H:%M}"
