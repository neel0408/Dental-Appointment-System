import datetime

from django.core.management.base import BaseCommand
from django.utils import timezone

from dental_app.models import Appointment, Notification
from dental_app.utils import send_logged_email


class Command(BaseCommand):
    help = 'Sends 1-hour appointment reminders to patients via email and dashboard notification.'

    def handle(self, *args, **options):

        now = timezone.localtime()

        today = now.date()
        tomorrow = today + datetime.timedelta(days=1)

        # Get today's and tomorrow's upcoming appointments
        upcoming_appts = Appointment.objects.filter(
            appointment_date__in=[today, tomorrow],
            status__in=['Confirmed', 'Pending', 'Rescheduled'],
            reminder_sent=False
        ).select_related(
            'patient',
            'dentist',
            'service'
        )

        count = 0

        for appt in upcoming_appts:

            # Combine appointment date + time
            appointment_datetime = timezone.make_aware(
                datetime.datetime.combine(
                    appt.appointment_date,
                    appt.appointment_time
                ),
                timezone.get_current_timezone()
            )

            # Calculate minutes remaining
            minutes_until = (
                appointment_datetime - now
            ).total_seconds() / 60

            # Send reminder only when appointment is
            # approximately 1 hour away (59 to 61 minutes)
            if not (59 <= minutes_until <= 61):
                continue

            patient = appt.patient
            dentist = appt.dentist
            service = appt.service

            subject = "Appointment Reminder – 1 Hour"

            time_str = appt.appointment_time.strftime('%I:%M %p')
            date_str = appt.appointment_date.strftime('%B %d, %Y')

            room_number = getattr(
                getattr(dentist, 'dentist_profile', None),
                'room_number',
                '101'
            )

            message = (
                f"Hello {patient.get_full_name()},\n\n"

                f"This is a friendly reminder that your appointment "
                f"for {service.name} with Dr. {dentist.get_full_name()} "
                f"is scheduled at {time_str} on {date_str}.\n\n"

                f"Clinic Location: SmileDental Central Clinic, "
                f"Room {room_number}\n"

                f"Appointment ID: #{appt.id}\n\n"

                f"Please arrive 10 minutes prior to your scheduled time.\n\n"

                f"Thank you for choosing SmileDental."
            )

            # Send Email
            send_logged_email(
                subject=subject,
                message=message,
                recipient_list=[patient.email],
                email_type='1-Hour Reminder',
                appointment=appt
            )

            # Create Dashboard Notification
            Notification.objects.create(
                user=patient,
                title="Appointment Reminder (1 Hour)",
                message=(
                    f"Reminder: Your appointment #{appt.id} "
                    f"with Dr. {dentist.get_full_name()} "
                    f"is at {time_str}."
                ),
                notification_type="warning"
            )

            # Mark reminder as sent
            appt.reminder_sent = True
            appt.reminder_sent_at = timezone.now()

            appt.save(
                update_fields=[
                    'reminder_sent',
                    'reminder_sent_at'
                ]
            )

            count += 1

            self.stdout.write(
                f"Reminder sent for Appointment #{appt.id}"
            )

        self.stdout.write(
            self.style.SUCCESS(
                f"Successfully sent {count} appointment reminders."
            )
        )