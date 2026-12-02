"""HTML and plain-text lead notifications matching the Flask form workflows."""
import logging
import re

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.mail import EmailMultiAlternatives
from django.core.validators import validate_email
from django.template.loader import render_to_string

logger = logging.getLogger(__name__)

_FORM_DETAILS = {
    "contact": {
        "title": "General Contact Inquiry",
        "reply_subject": "We've received your message",
        "next_step": "Our team will review your message and get back to you within 24 hours.",
    },
    "real_estate": {
        "title": "Real Estate Strategy Call Request",
        "reply_subject": "Your real estate request is received",
        "next_step": "A real estate growth specialist will reach out to schedule your strategy call.",
    },
    "virtual_tours": {
        "title": "Virtual Tours Quote Request",
        "reply_subject": "Your virtual tours quote request is received",
        "next_step": "Our virtual tours team will send a quote and timeline for your project.",
    },
    "digital_marketing": {
        "title": "Digital Marketing Audit Request",
        "reply_subject": "Your marketing audit request is received",
        "next_step": "Our marketing team will review your details and share initial recommendations.",
    },
    "content_creation": {
        "title": "Content Creation Inquiry",
        "reply_subject": "Your content creation inquiry is received",
        "next_step": "A creative strategist will reach out with next steps tailored to your brief.",
    },
}


def _clean(value):
    return str(value or "").strip()


def _email(value):
    value = _clean(value)
    if not value:
        return ""
    try:
        validate_email(value)
    except ValidationError:
        return ""
    return value


def _humanize(key):
    value = str(key or "").strip().replace("_", " ")
    value = re.sub(r"([a-z0-9])([A-Z])", r"\1 \2", value)
    value = re.sub(r"([A-Z]+)([A-Z][a-z])", r"\1 \2", value)
    return " ".join(value.split()).title()


def _form_fields(data):
    rows = []
    for key in data.keys():
        values = data.getlist(key) if hasattr(data, "getlist") else [data.get(key, "")]
        if len(values) == 1:
            value = _clean(values[0])[:8000]
        else:
            value = "; ".join(_clean(item)[:8000] for item in values if _clean(item))
        rows.append((_humanize(key) or str(key), value))
    return rows


def _send(message):
    try:
        message.send(fail_silently=True)
    except Exception:
        # The lead is already saved; email transport failures must not discard it.
        logger.exception("Lead email delivery failed.")


def send_lead_notifications(form_type, source_path, form_data):
    """Send the original styled staff alert and tailored customer confirmation."""
    details = _FORM_DETAILS.get(form_type, {
        "title": form_type.replace("_", " ").title(),
        "reply_subject": "Thank you for contacting us",
        "next_step": "Our team will be in touch shortly.",
    })
    title = details["title"]
    fields = _form_fields(form_data)
    field_values = {str(key): _clean(form_data.get(key)) for key in form_data.keys()}
    email = _email(field_values.get("email"))
    recipients = [item.strip() for item in settings.MAIL_TO.split(",") if item.strip()]
    cc = [item.strip() for item in settings.MAIL_CC.split(",") if item.strip()]

    if recipients:
        html = render_to_string("emails/form-notification.html", {
            "title": title, "form_key": form_type.replace("_", "-"),
            "source_path": source_path, "fields": fields,
        })
        text = "\n".join(
            [f"{title} ({form_type.replace('_', '-')})", f"Path: {source_path}", ""]
            + [f"- {label}: {value or '(empty)'}" for label, value in fields]
        )
        staff_message = EmailMultiAlternatives(
            subject=f"[AfriPixel] New {title}", body=text,
            from_email=settings.DEFAULT_FROM_EMAIL, to=recipients, cc=cc,
            reply_to=[email] if email else [],
        )
        staff_message.attach_alternative(html, "text/html")
        _send(staff_message)

    if not email:
        return

    recipient_name = field_values.get("fullName") if form_type == "virtual_tours" else field_values.get("name")
    recipient_name = recipient_name or "there"
    html = render_to_string("emails/form-auto-reply.html", {
        "recipient_name": recipient_name, "title": title, "next_step": details["next_step"],
    })
    text = "\n".join([
        f"Hi {recipient_name},", "",
        f"Thank you for contacting AfriPixel about: {title}.",
        details["next_step"], "", "AfriPixel Pinnacle Solutions",
        "support@afripixelsolutions.com", "+254 714 893 057",
    ])
    auto_reply = EmailMultiAlternatives(
        subject=f"[AfriPixel] {details['reply_subject']}", body=text,
        from_email=settings.DEFAULT_FROM_EMAIL, to=[email],
        reply_to=[recipients[0]] if recipients else [],
    )
    auto_reply.attach_alternative(html, "text/html")
    _send(auto_reply)