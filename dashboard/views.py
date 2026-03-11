from django.contrib.auth.decorators import login_required
from django.shortcuts import render, redirect, get_object_or_404
from django.core.mail import EmailMessage, get_connection
from django.conf import settings
from django.contrib import messages
from django.db.models import Count
import uuid as _uuid

from .models import SentEmail, EmailReply, SMTPConfig
from .forms import ComposeEmailForm, LogReplyForm, SMTPConfigForm
from .imap_service import check_replies_for_user


def _get_smtp_connection(smtp_cfg):
    """Build a Django SMTP connection from the user's SMTPConfig."""
    use_tls = smtp_cfg.encryption == "tls"
    use_ssl = smtp_cfg.encryption == "ssl"
    return get_connection(
        backend="django.core.mail.backends.smtp.EmailBackend",
        host=smtp_cfg.smtp_host,
        port=smtp_cfg.smtp_port,
        username=smtp_cfg.username,
        password=smtp_cfg.password,
        use_tls=use_tls,
        use_ssl=use_ssl,
        fail_silently=False,
    )


@login_required
def dashboard(request):
    """Main dashboard – summary stats and recent emails."""
    emails = SentEmail.objects.filter(sender=request.user).annotate(
        num_replies=Count("replies")
    )
    total_sent = emails.filter(status="sent").count()
    total_failed = emails.filter(status="failed").count()
    total_replies = EmailReply.objects.filter(original_email__sender=request.user).count()
    emails_with_replies = emails.filter(num_replies__gt=0).count()
    has_smtp = SMTPConfig.objects.filter(user=request.user).exists()

    context = {
        "emails": emails[:10],
        "total_sent": total_sent,
        "total_failed": total_failed,
        "total_replies": total_replies,
        "emails_with_replies": emails_with_replies,
        "has_smtp": has_smtp,
    }
    return render(request, "dashboard/index.html", context)


@login_required
def compose_email(request):
    """Compose and send an email via the user's SMTP configuration."""
    try:
        smtp_cfg = SMTPConfig.objects.get(user=request.user)
    except SMTPConfig.DoesNotExist:
        messages.error(request, "Please configure your SMTP settings before sending emails.")
        return redirect("dashboard:smtp_settings")

    if request.method == "POST":
        form = ComposeEmailForm(request.POST)
        if form.is_valid():
            email_obj = form.save(commit=False)
            email_obj.sender = request.user
            try:
                connection = _get_smtp_connection(smtp_cfg)
                # Generate a Message-ID so we can match replies later
                generated_msg_id = f"<{_uuid.uuid4()}@{smtp_cfg.smtp_host}>"
                msg = EmailMessage(
                    subject=email_obj.subject,
                    body=email_obj.body,
                    from_email=smtp_cfg.from_email,
                    to=[email_obj.recipient],
                    connection=connection,
                    headers={"Message-ID": generated_msg_id},
                )
                msg.send(fail_silently=False)
                email_obj.message_id = generated_msg_id
                email_obj.status = "sent"
                email_obj.save()
                messages.success(request, f"Email sent to {email_obj.recipient}.")
                return redirect("dashboard:detail", pk=email_obj.pk)
            except Exception as e:
                email_obj.status = "failed"
                email_obj.error_message = str(e)
                email_obj.save()
                messages.error(request, f"Failed to send email: {e}")
    else:
        form = ComposeEmailForm()
    return render(request, "dashboard/compose.html", {"form": form})


@login_required
def email_detail(request, pk):
    """View a sent email and its replies."""
    email = get_object_or_404(SentEmail, pk=pk, sender=request.user)
    replies = email.replies.all()
    return render(request, "dashboard/detail.html", {"email": email, "replies": replies})


@login_required
def log_reply(request, pk):
    """Manually log a reply for a sent email."""
    email = get_object_or_404(SentEmail, pk=pk, sender=request.user)
    if request.method == "POST":
        form = LogReplyForm(request.POST)
        if form.is_valid():
            reply = form.save(commit=False)
            reply.original_email = email
            reply.save()
            messages.success(request, "Reply logged.")
            return redirect("dashboard:detail", pk=email.pk)
    else:
        form = LogReplyForm(initial={"replier_email": email.recipient, "subject": f"Re: {email.subject}"})
    return render(request, "dashboard/log_reply.html", {"form": form, "email": email})


@login_required
def sent_list(request):
    """List all sent emails."""
    emails = (
        SentEmail.objects.filter(sender=request.user)
        .annotate(num_replies=Count("replies"))
    )
    return render(request, "dashboard/sent_list.html", {"emails": emails})


@login_required
def replies_list(request):
    """List all replies across all sent emails."""
    replies = EmailReply.objects.filter(
        original_email__sender=request.user
    ).select_related("original_email")
    return render(request, "dashboard/replies_list.html", {"replies": replies})


@login_required
def check_replies(request):
    """Check the user's IMAP inbox for replies to sent emails."""
    new_count, errors = check_replies_for_user(request.user)
    if errors:
        for err in errors:
            messages.error(request, err)
    elif new_count > 0:
        messages.success(request, f"Found {new_count} new {'reply' if new_count == 1 else 'replies'}!")
    else:
        messages.info(request, "No new replies found.")
    return redirect("dashboard:replies_list")


@login_required
def smtp_settings(request):
    """Configure SMTP settings for the current user."""
    try:
        smtp_cfg = SMTPConfig.objects.get(user=request.user)
    except SMTPConfig.DoesNotExist:
        smtp_cfg = None

    if request.method == "POST":
        form = SMTPConfigForm(request.POST, instance=smtp_cfg)
        if form.is_valid():
            cfg = form.save(commit=False)
            cfg.user = request.user
            cfg.save()
            messages.success(request, "SMTP settings saved.")
            return redirect("dashboard:smtp_settings")
    else:
        form = SMTPConfigForm(instance=smtp_cfg)
    return render(request, "dashboard/smtp_settings.html", {"form": form, "smtp_cfg": smtp_cfg})


@login_required
def test_smtp(request):
    """Send a test email to verify SMTP configuration."""
    try:
        smtp_cfg = SMTPConfig.objects.get(user=request.user)
    except SMTPConfig.DoesNotExist:
        messages.error(request, "Please configure your SMTP settings first.")
        return redirect("dashboard:smtp_settings")

    try:
        connection = _get_smtp_connection(smtp_cfg)
        msg = EmailMessage(
            subject="Test Email from Email Dashboard",
            body="This is a test email to verify your SMTP settings are working correctly.",
            from_email=smtp_cfg.from_email,
            to=[smtp_cfg.from_email],
            connection=connection,
        )
        msg.send(fail_silently=False)
        messages.success(request, f"Test email sent successfully to {smtp_cfg.from_email}!")
    except Exception as e:
        messages.error(request, f"SMTP test failed: {e}")
    return redirect("dashboard:smtp_settings")
