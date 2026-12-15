from django.core.management.base import BaseCommand
from django.utils import timezone
import datetime
from dental_app.models import Appointment
from dental_app.utils import send_email_notification

class Command(BaseCommand):
    help = 'Sends automated reminders for upcoming appointments (Feature 10).'

    def handle(self, *args, **options):
        # Find appointments that are tomorrow and confirmed
        tomorrow = timezone.now().date() + datetime.timedelta(days=1)
        upcoming = Appointment.objects.filter(
            appointment_date=tomorrow,
            status=Appointment.Status.CONFIRMED
        ).select_related('patient', 'dentist')

        count_tomorrow = 0
        for appt in upcoming:
            subject = f"Reminder: Upcoming Appointment with Dr. {appt.dentist.get_full_name()}"
            body = (f"Hello {appt.patient.get_full_name()},\n\n"
                    f"This is a friendly 24-hour reminder for your appointment tomorrow at {appt.appointment_time}.\n"
                    f"Please arrive 10 minutes early.\n\n"
                    f"Thank you,\nSmileDental Team")
            
            # Send notification
            send_email_notification(appt.patient.email, subject, body)
            count_tomorrow += 1

        # 2-hour reminder logic
        today = timezone.now().date()
        current_time = timezone.now().time()
        two_hours_from_now = (timezone.now() + datetime.timedelta(hours=2)).time()
        
        upcoming_today = Appointment.objects.filter(
            appointment_date=today,
            appointment_time__gt=current_time,
            appointment_time__lte=two_hours_from_now,
            status=Appointment.Status.CONFIRMED
        ).select_related('patient', 'dentist')
        
        count_today = 0
        for appt in upcoming_today:
            subject = f"Urgent Reminder: Appointment in less than 2 hours"
            body = (f"Hello {appt.patient.get_full_name()},\n\n"
                    f"Your appointment with Dr. {appt.dentist.get_full_name()} is scheduled for today at {appt.appointment_time}.\n"
                    f"Please make sure you are on time.\n\n"
                    f"Thank you,\nSmileDental Team")
            
            send_email_notification(appt.patient.email, subject, body)
            count_today += 1

        self.stdout.write(self.style.SUCCESS(f'Sent {count_tomorrow} 24-hour reminders and {count_today} 2-hour reminders.'))
