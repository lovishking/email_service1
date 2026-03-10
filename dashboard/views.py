from django.contrib.auth.decorators import login_required
from django.shortcuts import render, redirect, get_object_or_404
from django.core.mail import send_mail
from django.conf import settings
from django.contrib import messages
from django.db.models import Count

from .models import SentEmail, EmailReply
from .forms import ComposeEmailForm, LogReplyForm


@login_required
def dashboard(request):
    """Main dashboard – summary stats and recent emails."""
    emails = SentEmail.objects.filter(sender=request.user).annotate(
        num_replies=Count("replies")
    )
    total_sent = emails.count()
    total_replies = EmailReply.objects.filter(original_email__sender=request.user).count()
    emails_with_replies = emails.filter(num_replies__gt=0).count()

    context = {
        "emails": emails[:10],
        "total_sent": total_sent,
        "total_replies": total_replies,
        "emails_with_replies": emails_with_replies,
    }
    return render(request, "dashboard/index.html", context)


@login_required
def compose_email(request):
    """Compose and send an email."""
    if request.method == "POST":
        form = ComposeEmailForm(request.POST)
        if form.is_valid():
            email_obj = form.save(commit=False)
            email_obj.sender = request.user
            try:
                send_mail(
                    subject=email_obj.subject,
                    message=email_obj.body,
                    from_email=settings.DEFAULT_FROM_EMAIL,
                    recipient_list=[email_obj.recipient],
                    fail_silently=False,
                )
                email_obj.save()
                messages.success(request, f"Email sent to {email_obj.recipient}.")
                return redirect("dashboard:detail", pk=email_obj.pk)
            except Exception as e:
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
