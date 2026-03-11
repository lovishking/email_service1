from django.urls import path
from . import views

app_name = "dashboard"

urlpatterns = [
    path("", views.dashboard, name="index"),
    path("compose/", views.compose_email, name="compose"),
    path("sent/", views.sent_list, name="sent_list"),
    path("replies/", views.replies_list, name="replies_list"),
    path("replies/check/", views.check_replies, name="check_replies"),
    path("email/<uuid:pk>/", views.email_detail, name="detail"),
    path("email/<uuid:pk>/log-reply/", views.log_reply, name="log_reply"),
    path("settings/smtp/", views.smtp_settings, name="smtp_settings"),
    path("settings/smtp/test/", views.test_smtp, name="test_smtp"),
]
