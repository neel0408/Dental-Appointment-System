import hmac
import hashlib
from io import BytesIO
import razorpay
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import A4

from django.core.mail import EmailMessage
from django.conf import settings
from .models import EmailLog, Waitlist, Notification, DentistProfile, Review


def send_logged_email(
    subject,
    message,
    recipient_list,
    email_type,
    appointment=None,
    html_message=None,
    attachment=None,
    pdf_attachments=None
):
    """
    Sends email and records entry in EmailLog.
    Supports single or list of PDF/file attachments.
    """
    if isinstance(recipient_list, str):
        recipient_list = [recipient_list]

    from_email = getattr(
        settings,
        'DEFAULT_FROM_EMAIL',
        'noreply@smiledental.com'
    )

    attachments_to_add = []
    if attachment:
        if isinstance(attachment, list):
            attachments_to_add.extend(attachment)
        elif isinstance(attachment, dict):
            attachments_to_add.append(attachment)
    if pdf_attachments:
        if isinstance(pdf_attachments, list):
            attachments_to_add.extend(pdf_attachments)
        elif isinstance(pdf_attachments, dict):
            attachments_to_add.append(pdf_attachments)

    for recipient in recipient_list:
        if not recipient:
            continue
        try:
            email = EmailMessage(
                subject=subject,
                body=message,
                from_email=from_email,
                to=[recipient],
            )

            if html_message:
                email.content_subtype = 'html'

            for item in attachments_to_add:
                filename = item.get('filename', 'document.pdf')
                content = item.get('content')
                mimetype = item.get('mimetype', 'application/pdf')
                if content:
                    email.attach(filename, content, mimetype)

            email.send(fail_silently=False)

            EmailLog.objects.create(
                recipient=recipient,
                subject=subject,
                email_type=email_type,
                appointment=appointment,
                status='Sent'
            )

        except Exception as e:
            EmailLog.objects.create(
                recipient=recipient,
                subject=subject,
                email_type=email_type,
                appointment=appointment,
                status='Failed',
                error_message=str(e)
            )


def send_email_notification(to_email, subject, message, pdf_attachments=None):
    """Backward compatible helper wrapper"""
    return send_logged_email(
        subject=subject,
        message=message,
        recipient_list=[to_email] if to_email else [],
        email_type='Notification',
        attachment=pdf_attachments
    )


def generate_receipt_pdf(appointment):
    """
    Generate a PDF payment receipt for an appointment.
    """
    payment = getattr(appointment, 'payment', None)
    if not payment:
        return None

    buffer = BytesIO()
    pdf = canvas.Canvas(buffer, pagesize=A4)
    width, height = A4

    pdf.setFont("Helvetica-Bold", 20)
    pdf.drawCentredString(width / 2, height - 60, "SmileDental")

    pdf.setFont("Helvetica-Bold", 14)
    pdf.drawCentredString(width / 2, height - 85, "PAYMENT RECEIPT")

    pdf.line(50, height - 105, width - 50, height - 105)

    y = height - 140
    pdf.setFont("Helvetica", 11)

    details = [
        ("Invoice Number", payment.invoice_number),
        ("Transaction ID", payment.transaction_id),
        ("Patient", appointment.patient.get_full_name()),
        ("Patient Email", appointment.patient.email),
        ("Dentist", f"Dr. {appointment.dentist.get_full_name()}"),
        ("Service", appointment.service.name),
        ("Appointment Date", str(appointment.appointment_date)),
        ("Appointment Time", appointment.appointment_time.strftime("%I:%M %p")),
        ("Payment Method", payment.payment_method),
        ("Payment Status", payment.status),
    ]

    for label, value in details:
        pdf.setFont("Helvetica-Bold", 10)
        pdf.drawString(60, y, f"{label}:")
        pdf.setFont("Helvetica", 10)
        pdf.drawString(190, y, str(value))
        y -= 25

    y -= 10
    pdf.line(50, y, width - 50, y)
    y -= 30
    pdf.setFont("Helvetica-Bold", 14)
    pdf.drawString(60, y, "Total Amount:")
    pdf.drawRightString(width - 60, y, f"Rs. {payment.amount}")

    y -= 60
    pdf.setFont("Helvetica", 10)
    pdf.drawCentredString(width / 2, y, "Thank you for choosing SmileDental.")
    pdf.drawCentredString(width / 2, y - 18, "This is a computer-generated receipt.")

    pdf.save()
    buffer.seek(0)
    return buffer.getvalue()


def generate_invoice_pdf(payment):
    """
    Generate a PDF invoice for a payment.
    """
    buffer = BytesIO()
    pdf = canvas.Canvas(buffer, pagesize=A4)
    width, height = A4

    pdf.setFont("Helvetica-Bold", 20)
    pdf.drawCentredString(width / 2, height - 60, "SmileDental")
    pdf.setFont("Helvetica-Bold", 14)
    pdf.drawCentredString(width / 2, height - 85, "INVOICE")
    pdf.line(50, height - 105, width - 50, height - 105)

    y = height - 140
    pdf.setFont("Helvetica", 11)
    appt = payment.appointment
    details = [
        ("Invoice Number", payment.invoice_number),
        ("Transaction ID", payment.transaction_id),
        ("Patient", appt.patient.get_full_name()),
        ("Patient Email", appt.patient.email),
        ("Dentist", f"Dr. {appt.dentist.get_full_name()}"),
        ("Service", appt.service.name),
        ("Appointment Date", str(appt.appointment_date)),
        ("Appointment Time", appt.appointment_time.strftime("%I:%M %p")),
        ("Payment Method", payment.payment_method),
        ("Payment Status", payment.status),
    ]

    for label, value in details:
        pdf.setFont("Helvetica-Bold", 10)
        pdf.drawString(60, y, f"{label}:")
        pdf.setFont("Helvetica", 10)
        pdf.drawString(190, y, str(value))
        y -= 25

    y -= 10
    pdf.line(50, y, width - 50, y)
    y -= 30
    pdf.setFont("Helvetica-Bold", 14)
    pdf.drawString(60, y, "Total Amount:")
    pdf.drawRightString(width - 60, y, f"Rs. {payment.amount}")

    y -= 60
    pdf.setFont("Helvetica", 10)
    pdf.drawCentredString(width / 2, y, "Thank you for choosing SmileDental.")
    pdf.drawCentredString(width / 2, y - 18, "This is a computer-generated invoice.")

    pdf.save()
    buffer.seek(0)
    return buffer.getvalue()


def generate_prescription_pdf(prescription):
    """
    Generate a PDF prescription for an appointment.
    """
    buffer = BytesIO()
    pdf = canvas.Canvas(buffer, pagesize=A4)
    width, height = A4

    pdf.setFont("Helvetica-Bold", 20)
    pdf.drawCentredString(width / 2, height - 60, "SmileDental")
    pdf.setFont("Helvetica-Bold", 14)
    pdf.drawCentredString(width / 2, height - 85, "PRESCRIPTION")
    pdf.line(50, height - 105, width - 50, height - 105)

    y = height - 140
    pdf.setFont("Helvetica", 11)
    appt = prescription.appointment
    details = [
        ("Prescription ID", f"RX-{prescription.id}"),
        ("Patient", appt.patient.get_full_name()),
        ("Dentist", f"Dr. {appt.dentist.get_full_name()}"),
        ("Service", appt.service.name),
        ("Date", prescription.created_at.strftime('%Y-%m-%d')),
        ("Diagnosis", prescription.diagnosis),
        ("Medicines", prescription.medicines),
        ("Advice", prescription.advice or 'N/A'),
        ("Follow-up Date", prescription.follow_up_date.strftime('%Y-%m-%d') if prescription.follow_up_date else 'N/A'),
    ]

    for label, value in details:
        pdf.setFont("Helvetica-Bold", 10)
        pdf.drawString(60, y, f"{label}:")
        pdf.setFont("Helvetica", 10)
        val_str = str(value)
        if len(val_str) > 50:
            pdf.drawString(190, y, val_str[:50])
            y -= 15
            pdf.drawString(190, y, val_str[50:])
        else:
            pdf.drawString(190, y, val_str)
        y -= 25

    y -= 10
    pdf.line(50, y, width - 50, y)
    y -= 40
    pdf.setFont("Helvetica", 10)
    pdf.drawCentredString(width / 2, y, "Get well soon! - SmileDental")
    pdf.drawCentredString(width / 2, y - 18, "This is a computer-generated prescription.")

    pdf.save()
    buffer.seek(0)
    return buffer.getvalue()


def verify_razorpay_signature(order_id, payment_id, signature):
    """
    Verifies Razorpay payment signature securely on backend.
    """
    key_secret = getattr(settings, 'RAZORPAY_KEY_SECRET', 'rzp_test_secret_12345')
    client = razorpay.Client(auth=(getattr(settings, 'RAZORPAY_KEY_ID', 'rzp_test_key_12345'), key_secret))
    try:
        params_dict = {
            'razorpay_order_id': order_id,
            'razorpay_payment_id': payment_id,
            'razorpay_signature': signature
        }
        client.utility.verify_payment_signature(params_dict)
        return True
    except Exception:
        generated_signature = hmac.new(
            key_secret.encode('utf-8'),
            f"{order_id}|{payment_id}".encode('utf-8'),
            hashlib.sha256
        ).hexdigest()
        return generated_signature == signature


def calculate_dentist_score(dentist_profile):
    """
    Calculates transparent, objective score for 'Best Doctor' ranking.
    Score = Rating (40%) + Experience (30%) + Reviews (20%) + Fee (10% inverse)
    """
    rating_val = float(dentist_profile.rating or 4.0)
    exp_val = min(float(dentist_profile.experience_years or 1), 25.0) / 25.0 * 5.0
    review_count = float(Review.objects.filter(dentist=dentist_profile.user).count())
    rev_val = min(review_count, 50.0) / 50.0 * 5.0
    fee_val = max(1.0, 5.0 - (float(dentist_profile.consultation_fee or 50.0) / 40.0))

    score = (rating_val * 0.40) + (exp_val * 0.30) + (rev_val * 0.20) + (fee_val * 0.10)
    return round(score, 2)


def check_and_notify_waitlist(dentist_user, appointment_date):
    """
    Notifies waitlisted patients when a slot opens up.
    """
    waitlisted = Waitlist.objects.filter(
        dentist=dentist_user,
        desired_date=appointment_date,
        is_notified=False
    )
    for item in waitlisted:
        subject = f"Slot Available with Dr. {dentist_user.get_full_name()}!"
        msg = f"Hello {item.patient.get_full_name()},\n\nA slot has become available with Dr. {dentist_user.get_full_name()} on {appointment_date} for {item.service.name}. Log in to book now!"
        send_logged_email(subject, msg, [item.patient.email], 'Waitlist Notification', appointment=None)
        Notification.objects.create(
            user=item.patient,
            title="Waitlist Alert - Slot Opened!",
            message=msg,
            notification_type="success"
        )
        item.is_notified = True
        item.save()
