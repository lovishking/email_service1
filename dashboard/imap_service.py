"""
IMAP service to connect to a user's mailbox and discover replies
to emails that were sent through the dashboard.
"""
import imaplib
import email
import email.utils
import logging
from datetime import timedelta
from email.header import decode_header

from django.utils import timezone

from .models import SMTPConfig, SentEmail, EmailReply

logger = logging.getLogger(__name__)


def _decode_header_value(value):
    """Decode an email header that may be encoded (RFC 2047)."""
    if value is None:
        return ""
    decoded_parts = decode_header(value)
    result = []
    for part, charset in decoded_parts:
        if isinstance(part, bytes):
            result.append(part.decode(charset or "utf-8", errors="replace"))
        else:
            result.append(part)
    return "".join(result)


def _get_body(msg):
    """Extract the plain-text body from an email message."""
    if msg.is_multipart():
        for part in msg.walk():
            content_type = part.get_content_type()
            disposition = str(part.get("Content-Disposition", ""))
            if content_type == "text/plain" and "attachment" not in disposition:
                payload = part.get_payload(decode=True)
                charset = part.get_content_charset() or "utf-8"
                return payload.decode(charset, errors="replace")
        return ""
    else:
        payload = msg.get_payload(decode=True)
        charset = msg.get_content_charset() or "utf-8"
        return payload.decode(charset, errors="replace") if payload else ""


def _extract_sender(msg):
    """Return (name, email_address) from the From header."""
    from_hdr = _decode_header_value(msg.get("From", ""))
    name, addr = email.utils.parseaddr(from_hdr)
    return name, addr.lower()


def _is_reply(msg):
    """Check if an email looks like a reply (has reply headers or Re: subject)."""
    if msg.get("In-Reply-To"):
        return True
    if msg.get("References"):
        return True
    subject = _decode_header_value(msg.get("Subject", "")).lower().strip()
    return subject.startswith("re:") or subject.startswith("re :")


def check_replies_for_user(user):
    """
    Connect to the user's IMAP server and find replies to sent emails.
    Returns (new_replies_count, errors_list).
    """
    try:
        smtp_cfg = SMTPConfig.objects.get(user=user)
    except SMTPConfig.DoesNotExist:
        return 0, ["IMAP not configured."]

    if not smtp_cfg.imap_host:
        return 0, ["IMAP host not configured. Please set it in Settings."]

    # Gather sent emails to match against
    sent_emails = SentEmail.objects.filter(sender=user, status="sent")
    if not sent_emails.exists():
        return 0, []

    # Build lookup structures
    recipients_to_emails = {}  # recipient_email -> list of SentEmail
    subjects_to_emails = {}    # normalised subject -> list of SentEmail
    sent_message_ids = set()   # our own sent message IDs to avoid matching them as replies
    for se in sent_emails:
        recip = se.recipient.lower()
        recipients_to_emails.setdefault(recip, []).append(se)

        norm_subj = se.subject.lower().strip()
        subjects_to_emails.setdefault(norm_subj, []).append(se)

        if se.message_id:
            sent_message_ids.add(se.message_id)

    # Already-seen IMAP Message-IDs to skip duplicates
    existing_msg_ids = set(
        EmailReply.objects.filter(
            original_email__sender=user, source="imap"
        ).exclude(imap_message_id="").values_list("imap_message_id", flat=True)
    )

    errors = []
    new_count = 0

    try:
        # Connect
        if smtp_cfg.imap_use_ssl:
            conn = imaplib.IMAP4_SSL(smtp_cfg.imap_host, smtp_cfg.imap_port)
        else:
            conn = imaplib.IMAP4(smtp_cfg.imap_host, smtp_cfg.imap_port)

        conn.login(smtp_cfg.username, smtp_cfg.password)

        # Search multiple folders — replies may be in INBOX, All Mail, or Sent
        folders_to_check = ["INBOX"]
        # Discover available folders and check Gmail-specific ones
        _, folder_list = conn.list()
        if folder_list:
            for f in folder_list:
                if isinstance(f, bytes):
                    decoded = f.decode("utf-8", errors="replace")
                    for gmail_folder in ('"[Gmail]/All Mail"', '"[Gmail]/Sent Mail"'):
                        if gmail_folder.strip('"') in decoded and gmail_folder not in folders_to_check:
                            folders_to_check.append(gmail_folder)

        since_date = smtp_cfg.last_checked_at or (timezone.now() - timedelta(days=30))
        since_str = since_date.strftime("%d-%b-%Y")

        for folder in folders_to_check:
            try:
                status, _ = conn.select(folder, readonly=True)
                if status != "OK":
                    continue
            except imaplib.IMAP4.error:
                continue

            _, msg_nums = conn.search(None, f'(SINCE "{since_str}")')
            if not msg_nums[0]:
                continue

            for num in msg_nums[0].split():
                try:
                    _, data = conn.fetch(num, "(RFC822)")
                    raw_email = data[0][1]
                    msg = email.message_from_bytes(raw_email)

                    msg_id = msg.get("Message-ID", "").strip()

                    # Skip if we already processed this message
                    if msg_id in existing_msg_ids:
                        continue

                    # Skip our own outgoing emails (not replies)
                    if msg_id in sent_message_ids:
                        continue

                    sender_name, sender_addr = _extract_sender(msg)
                    subject = _decode_header_value(msg.get("Subject", ""))

                    # Try to match this email to one of our sent emails
                    matched_email = _match_reply(
                        msg, sender_addr, subject,
                        recipients_to_emails, subjects_to_emails,
                        smtp_cfg.from_email.lower(),
                        sent_message_ids,
                    )

                    if matched_email is None:
                        continue

                    body = _get_body(msg)

                    EmailReply.objects.create(
                        original_email=matched_email,
                        replier_email=sender_addr,
                        replier_name=sender_name,
                        subject=subject,
                        body=body[:5000],
                        source="imap",
                        imap_message_id=msg_id,
                    )
                    existing_msg_ids.add(msg_id)
                    new_count += 1

                except Exception as e:
                    logger.warning("Error processing IMAP message %s: %s", num, e)
                    continue

        conn.close()
        conn.logout()

        smtp_cfg.last_checked_at = timezone.now()
        smtp_cfg.save(update_fields=["last_checked_at"])

    except imaplib.IMAP4.error as e:
        errors.append(f"IMAP error: {e}")
    except Exception as e:
        errors.append(f"Connection error: {e}")

    return new_count, errors


def _match_reply(msg, sender_addr, subject, recipients_to_emails, subjects_to_emails, our_email, sent_message_ids):
    """
    Try to match an incoming email to one of our sent emails.
    Uses In-Reply-To header, References header, and subject/sender matching.
    """
    # 1. Check In-Reply-To / References headers against stored message_ids
    in_reply_to = msg.get("In-Reply-To", "").strip()
    references = msg.get("References", "").strip().split()

    ref_ids = set()
    if in_reply_to:
        ref_ids.add(in_reply_to)
    ref_ids.update(references)

    if ref_ids:
        # Check if any referenced ID matches our sent emails
        matching_ids = ref_ids & sent_message_ids
        if matching_ids:
            match = SentEmail.objects.filter(message_id__in=matching_ids, status="sent").first()
            if match:
                return match
        # Also try DB lookup in case message_id wasn't in our cached set
        match = SentEmail.objects.filter(message_id__in=ref_ids, status="sent").first()
        if match:
            return match

    # 2. For emails from ourselves (e.g. self-test), only match via headers above
    #    Don't do subject matching for self-emails to avoid false positives
    if sender_addr == our_email:
        return None

    # 3. Match by sender address (reply from someone we emailed) + subject
    norm_subject = subject.lower().strip()
    clean_subject = norm_subject
    for prefix in ("re:", "re :", "fwd:", "fw:"):
        while clean_subject.startswith(prefix):
            clean_subject = clean_subject[len(prefix):].strip()

    if sender_addr in recipients_to_emails:
        candidates = recipients_to_emails[sender_addr]
        for se in candidates:
            if se.subject.lower().strip() == clean_subject:
                return se
        if len(candidates) == 1:
            return candidates[0]

    # 4. Subject-only matching — only if sender was a recipient
    if clean_subject in subjects_to_emails:
        candidates = subjects_to_emails[clean_subject]
        for se in candidates:
            if se.recipient.lower() == sender_addr:
                return se

    return None
