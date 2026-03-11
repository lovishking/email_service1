from django.contrib import admin
from .models import SentEmail, EmailReply, SMTPConfig


class EmailReplyInline(admin.TabularInline):
    model = EmailReply
    extra = 0
    readonly_fields = ("received_at",)


@admin.register(SentEmail)
class SentEmailAdmin(admin.ModelAdmin):
    list_display = ("recipient", "subject", "sender", "sent_at", "reply_count")
    list_filter = ("sent_at",)
    search_fields = ("recipient", "subject")
    inlines = [EmailReplyInline]


@admin.register(EmailReply)
class EmailReplyAdmin(admin.ModelAdmin):
    list_display = ("replier_email", "replier_name", "original_email", "received_at")
    list_filter = ("received_at",)
    search_fields = ("replier_email", "replier_name")


@admin.register(SMTPConfig)
class SMTPConfigAdmin(admin.ModelAdmin):
    list_display = ("user", "smtp_host", "smtp_port", "from_email", "updated_at")
    readonly_fields = ("created_at", "updated_at")
