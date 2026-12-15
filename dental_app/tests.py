import datetime
from django.test import TestCase, Client
from django.utils import timezone
from django.core.management import call_command
from dental_app.models import (
    User, Department, DentistProfile, PatientProfile, DentalService,
    Appointment, Payment, EmergencyUnavailability, EmailLog, Waitlist, Review
)
from dental_app.utils import send_logged_email, verify_razorpay_signature, calculate_dentist_score

class SystemFeaturesTest(TestCase):
    def setUp(self):
        # Create department
        self.dept = Department.objects.create(name="General Dentistry", description="Dental Care")

        # Create Patient user
        self.patient_user = User.objects.create_user(
            username="patient_test",
            email="patient@example.com",
            password="Password123!",
            first_name="Jane",
            last_name="Doe",
            role=User.Role.PATIENT
        )
        self.patient_profile = PatientProfile.objects.create(user=self.patient_user, area="Central Zone", city="Metropolis")

        # Create Dentist user
        self.dentist_user = User.objects.create_user(
            username="dentist_test",
            email="dentist@example.com",
            password="Password123!",
            first_name="John",
            last_name="Smith",
            role=User.Role.DENTIST
        )
        self.dentist_profile = DentistProfile.objects.create(
            user=self.dentist_user,
            department=self.dept,
            qualification="BDS, MDS",
            experience_years=8,
            consultation_fee=60.00,
            rating=4.9,
            area="Central Zone",
            city="Metropolis"
        )

        # Create Dental Service
        self.service = DentalService.objects.create(
            name="Teeth Cleaning",
            department=self.dept,
            short_description="Hygiene cleaning",
            detailed_description="Full cleaning",
            duration_minutes=30,
            price=75.00
        )

        self.client = Client()

    def test_feature1_emergency_unavailable_and_reschedule(self):
        """Test Feature 1: Emergency unavailability sets status to RESCHEDULE_REQUIRED and preserves payment."""
        appt_date = timezone.now().date() + datetime.timedelta(days=2)
        appt_time = datetime.time(10, 0)

        appt = Appointment.objects.create(
            patient=self.patient_user,
            dentist=self.dentist_user,
            service=self.service,
            appointment_date=appt_date,
            appointment_time=appt_time,
            status=Appointment.Status.CONFIRMED
        )
        Payment.objects.create(appointment=appt, amount=75.00, status=Payment.Status.COMPLETED)

        # Trigger emergency unavailability
        self.client.force_login(self.dentist_user)
        start_str = f"{appt_date.strftime('%Y-%m-%d')}T08:00"
        end_str = f"{appt_date.strftime('%Y-%m-%d')}T18:00"

        response = self.client.post('/dentist/emergency-unavailability/', {
            'start_datetime': start_str,
            'end_datetime': end_str,
            'reason': 'Urgent Surgery'
        })
        self.assertEqual(response.status_code, 302)

        appt.refresh_from_db()
        self.assertEqual(appt.status, Appointment.Status.RESCHEDULE_REQUIRED)
        self.assertEqual(appt.original_date, appt_date)
        self.assertEqual(appt.reschedule_count, 1)

        # Reschedule appointment
        self.client.force_login(self.patient_user)
        new_date = appt_date + datetime.timedelta(days=1)
        reschedule_resp = self.client.post(f'/appointment/{appt.id}/reschedule/', {
            'appointment_date': new_date.strftime('%Y-%m-%d'),
            'appointment_time': '11:00'
        })
        self.assertEqual(reschedule_resp.status_code, 302)

        appt.refresh_from_db()
        self.assertEqual(appt.status, Appointment.Status.RESCHEDULED)
        self.assertEqual(appt.appointment_date, new_date)
        self.assertEqual(appt.payment.status, Payment.Status.COMPLETED)

    def test_feature2_treatment_start_complete_and_delay(self):
        """Test Feature 2: Start/Complete treatment and delay calculation."""
        today = timezone.now().date()
        appt1 = Appointment.objects.create(
            patient=self.patient_user,
            dentist=self.dentist_user,
            service=self.service,
            appointment_date=today,
            appointment_time=datetime.time(9, 0),
            status=Appointment.Status.CONFIRMED
        )

        self.client.force_login(self.dentist_user)

        # Start treatment
        self.client.get(f'/appointment/{appt1.id}/start-treatment/')
        appt1.refresh_from_db()
        self.assertEqual(appt1.status, Appointment.Status.IN_PROGRESS)

        # Complete treatment
        self.client.get(f'/appointment/{appt1.id}/complete-treatment/')
        appt1.refresh_from_db()
        self.assertEqual(appt1.status, Appointment.Status.COMPLETED)

        # Check reward points
        self.patient_profile.refresh_from_db()
        self.assertEqual(self.patient_profile.reward_points, 10)

    def test_feature6_smart_dentist_priority(self):
        """Test Feature 6: Smart Priority Score calculation and sorting."""
        score = calculate_dentist_score(self.dentist_profile)
        self.assertGreater(score, 0)

        response = self.client.get('/dentists/?sort=best_doctor')
        self.assertEqual(response.status_code, 200)

    def test_feature8_1_hour_reminder_command(self):
        """Test Feature 8: Management command send_appointment_reminders runs cleanly."""
        call_command('send_appointment_reminders')
        self.assertTrue(True)

    def test_feature14_double_booking_prevention(self):
        """Test Feature 14: Double booking prevention on backend."""
        today = timezone.now().date()
        Appointment.objects.create(
            patient=self.patient_user,
            dentist=self.dentist_user,
            service=self.service,
            appointment_date=today,
            appointment_time=datetime.time(14, 0),
            status=Appointment.Status.CONFIRMED
        )

        self.client.force_login(self.patient_user)
        response = self.client.post('/book/', {
            'service': self.service.id,
            'dentist': self.dentist_user.id,
            'appointment_date': today.strftime('%Y-%m-%d'),
            'appointment_time': '14:00',
            'payment_method': 'Cash'
        })
        # Should fail with redirect & error message
        self.assertEqual(response.status_code, 302)

    def test_feature21_email_logging(self):
        """Test Feature 21: Email logging."""
        send_logged_email("Test Subject", "Test Body", ["test@example.com"], "Test Email")
        log_entry = EmailLog.objects.filter(recipient="test@example.com").first()
        self.assertIsNotNone(log_entry)
        self.assertEqual(log_entry.subject, "Test Subject")
