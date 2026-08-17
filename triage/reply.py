"""
reply.py — Template-based reply drafting.

The drafted reply is not sent automatically — it is placed in the
worklist for the owner to review, edit if needed, and then send.
That human-in-the-loop step is explicit: the system helps the owner
respond faster, not replace them.

Templates are bilingual: if the message is in Arabic, the draft is in
Arabic. For mixed or unknown language, we default to English so the
owner knows what they are sending.
"""

from __future__ import annotations

from triage.models import Entities, Message

# --- English templates ---

_EN_TEMPLATES: dict[str, str] = {
    "order_status": (
        "Thank you for reaching out!\n\n"
        "I'm checking on your order{order_ref} right now and will have an "
        "update for you within 1 business day. If your order is urgent, "
        "please reply with your phone number and we'll call you.\n\n"
        "Best regards,\nCustomer Support"
    ),
    "refund_request": (
        "Thank you for contacting us regarding your refund request.\n\n"
        "I've flagged your case{order_ref} for our billing team. We process "
        "refunds within 3–5 business days. You'll receive a confirmation "
        "email once the refund is initiated.\n\n"
        "If you'd like to expedite this, please reply with the payment "
        "method used.\n\n"
        "Best regards,\nCustomer Support"
    ),
    "shipping_issue": (
        "I'm sorry to hear about the issue with your shipment{order_ref}.\n\n"
        "Please reply with:\n"
        "  1. Your order number (if not already provided)\n"
        "  2. A photo of the packaging/item (if damaged)\n\n"
        "We'll open an investigation with the courier immediately and "
        "arrange a replacement or refund within 2 business days.\n\n"
        "Best regards,\nCustomer Support"
    ),
    "product_question": (
        "Thank you for your question!\n\n"
        "We're happy to help. Could you please provide a bit more detail "
        "about what you need so we can give you the most accurate answer?\n\n"
        "Our team usually responds within a few hours.\n\n"
        "Best regards,\nCustomer Support"
    ),
    "complaint": (
        "I sincerely apologise for the experience you've had. "
        "This is not the standard we hold ourselves to.\n\n"
        "I'm escalating your case{order_ref} to our senior support team "
        "immediately. Someone will contact you within 4 hours to make "
        "this right.\n\n"
        "Thank you for bringing this to our attention.\n\n"
        "Best regards,\nSenior Customer Support"
    ),
    "spam": (
        "Thank you for your message. "
        "If you believe this was sent in error, please reply and we'll assist you."
    ),
    "other": (
        "Thank you for reaching out to us!\n\n"
        "We've received your message and will respond within 1 business day.\n\n"
        "Best regards,\nCustomer Support"
    ),
}

# --- Arabic templates ---

_AR_TEMPLATES: dict[str, str] = {
    "order_status": (
        "شكراً لتواصلك معنا!\n\n"
        "سنقوم بالتحقق من حالة طلبك{order_ref} على الفور وسنزودك بتحديث "
        "خلال يوم عمل واحد. إذا كان طلبك عاجلاً، يرجى الرد برقم هاتفك "
        "وسنتصل بك.\n\n"
        "مع أطيب التحيات،\nفريق خدمة العملاء"
    ),
    "refund_request": (
        "شكراً لتواصلك معنا بخصوص طلب الاسترداد.\n\n"
        "لقد أحلنا حالتك{order_ref} إلى فريق المدفوعات. تُعالَج المبالغ "
        "المستردة خلال 3-5 أيام عمل، وستصلك رسالة تأكيد بمجرد بدء الاسترداد.\n\n"
        "إذا أردت تسريع العملية، يرجى الرد بطريقة الدفع المستخدمة.\n\n"
        "مع أطيب التحيات،\nفريق خدمة العملاء"
    ),
    "shipping_issue": (
        "نعتذر عن المشكلة التي واجهتها مع شحنتك{order_ref}.\n\n"
        "يرجى الرد مرفقاً:\n"
        "  1. رقم طلبك (إن لم يكن موجوداً)\n"
        "  2. صورة للتغليف/المنتج (في حالة التلف)\n\n"
        "سنفتح تحقيقاً مع شركة الشحن فوراً ونرتب بديلاً أو استرداداً "
        "خلال يومي عمل.\n\n"
        "مع أطيب التحيات،\nفريق خدمة العملاء"
    ),
    "product_question": (
        "شكراً لسؤالك!\n\n"
        "يسعدنا مساعدتك. هل يمكنك إعطاءنا مزيداً من التفاصيل حتى نتمكن "
        "من تقديم أدق إجابة ممكنة؟\n\n"
        "يردّ فريقنا عادةً في غضون بضع ساعات.\n\n"
        "مع أطيب التحيات،\nفريق خدمة العملاء"
    ),
    "complaint": (
        "نعتذر بصدق عن التجربة التي مررت بها. هذا ليس معياراً نرضى به.\n\n"
        "لقد صعّدنا حالتك{order_ref} إلى فريق الدعم المتخصص فوراً، "
        "وسيتواصل معك أحد المختصين خلال 4 ساعات لحل المشكلة.\n\n"
        "شكراً لإخبارنا بذلك.\n\n"
        "مع أطيب التحيات،\nفريق الدعم المتقدم"
    ),
    "spam": (
        "شكراً لرسالتك. إذا كنت تعتقد أن هذا تم بالخطأ، يرجى الرد وسنساعدك."
    ),
    "other": (
        "شكراً لتواصلك معنا!\n\n"
        "استلمنا رسالتك وسنرد عليك خلال يوم عمل واحد.\n\n"
        "مع أطيب التحيات،\nفريق خدمة العملاء"
    ),
}


def draft_reply(
    category: str,
    language: str,
    entities: Entities,
    message: Message,
) -> str:
    """
    Select the appropriate template and fill in any extracted entities.

    Arabic reply for Arabic-language messages, English otherwise.
    """
    use_arabic = language == "ar"
    templates = _AR_TEMPLATES if use_arabic else _EN_TEMPLATES

    template = templates.get(category, templates["other"])

    # Format the order reference slot
    if entities.order_ids:
        order_ref = f" (order #{entities.order_ids[0]})"
    else:
        order_ref = ""

    return template.format(order_ref=order_ref)
