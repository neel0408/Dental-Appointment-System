import uuid
from django.db import models
from django.contrib.auth.models import AbstractUser
from django.utils.text import slugify
from django.core.validators import MinValueValidator, MaxValueValidator


class User(AbstractUser):
    class Role(models.TextChoices):
        PATIENT = 'PATIENT', 'Patient'
        DENTIST = 'DENTIST', 'Dentist'
        ADMIN = 'ADMIN', 'Administrator'
        RECEPTIONIST = 'RECEPTIONIST', 'Receptionist'

    role = models.CharField(max_length=20, choices=Role.choices, default=Role.PATIENT)
    phone = models.CharField(max_length=20, blank=True, null=True)
    gender = models.CharField(max_length=10, choices=[('Male', 'Male'), ('Female', 'Female'), ('Other', 'Other')], blank=True, null=True)
    date_of_birth = models.DateField(blank=True, null=True)
    profile_picture = models.ImageField(upload_to='profiles/', blank=True, null=True)
    address = models.TextField(blank=True, null=True)
    bio = models.TextField(blank=True, null=True)

    def is_patient(self):
        return self.role == self.Role.PATIENT or self.is_superuser

    def is_dentist(self):
        return self.role == self.Role.DENTIST

    def is_admin_user(self):
        return self.role == self.Role.ADMIN or self.is_superuser

    def __str__(self):
        full_name = self.get_full_name()
        return full_name if full_name else self.username


class Department(models.Model):
    name = models.CharField(max_length=100, unique=True)
    slug = models.SlugField(max_length=120, unique=True, blank=True)
    icon_class = models.CharField(max_length=50, default='fas fa-tooth')
    description = models.TextField()

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.name)
        super().save(*args, **kwargs)

    def __str__(self):
        return self.name


class DentistProfile(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='dentist_profile')
    department = models.ForeignKey(Department, on_delete=models.SET_NULL, null=True, related_name='dentists')
    qualification = models.CharField(max_length=200, default='BDS, MDS')
    experience_years = models.PositiveIntegerField(default=5)
    consultation_fee = models.DecimalField(max_digits=10, decimal_places=2, default=50.00)
    rating = models.DecimalField(max_digits=3, decimal_places=1, default=4.9)
    available_days = models.CharField(max_length=100, default='Monday,Tuesday,Wednesday,Thursday,Friday,Saturday')
    start_time = models.TimeField(default='09:00:00')
    end_time = models.TimeField(default='17:00:00')
    slot_duration_minutes = models.IntegerField(default=30)
    room_number = models.CharField(max_length=20, default='Room 101')
    accepts_emergency = models.BooleanField(default=True)
    area = models.CharField(max_length=100, default='Central Clinic Zone')
    city = models.CharField(max_length=100, default='Metropolis')
    pincode = models.CharField(max_length=20, default='100001')

    def __str__(self):
        return f"Dr. {self.user.get_full_name() or self.user.username} ({self.department})"


class PatientProfile(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='patient_profile')
    blood_group = models.CharField(max_length=5, blank=True, null=True)
    emergency_contact = models.CharField(max_length=20, blank=True, null=True)
    medical_history = models.TextField(blank=True, null=True)
    area = models.CharField(max_length=100, default='Central Clinic Zone')
    city = models.CharField(max_length=100, default='Metropolis')
    pincode = models.CharField(max_length=20, default='100001')
    reward_points = models.PositiveIntegerField(default=0)
    no_show_count = models.PositiveIntegerField(default=0)

    def __str__(self):
        return f"Patient: {self.user.get_full_name() or self.user.username}"


class DentalService(models.Model):
    name = models.CharField(max_length=150)
    department = models.ForeignKey(Department, on_delete=models.CASCADE, related_name='services')
    short_description = models.CharField(max_length=300)
    detailed_description = models.TextField()
    duration_minutes = models.IntegerField(default=45)
    price = models.DecimalField(max_digits=10, decimal_places=2)
    icon_class = models.CharField(max_length=50, default='fas fa-teeth')
    image_url = models.CharField(max_length=500, blank=True, null=True)
    is_popular = models.BooleanField(default=False)

    def __str__(self):
        return f"{self.name} (${self.price})"


class Appointment(models.Model):
    class Status(models.TextChoices):
        PENDING = 'Pending', 'Pending'
        CONFIRMED = 'Confirmed', 'Confirmed'
        RESCHEDULE_REQUIRED = 'Reschedule Required', 'Reschedule Required'
        RESCHEDULED = 'Rescheduled', 'Rescheduled'
        IN_PROGRESS = 'In Progress', 'In Progress'
        COMPLETED = 'Completed', 'Completed'
        CANCELLED = 'Cancelled', 'Cancelled'
        REJECTED = 'Rejected', 'Rejected'
        NO_SHOW = 'No Show', 'No Show'
        FAILED = 'Failed', 'Failed'

    patient = models.ForeignKey(User, on_delete=models.CASCADE, related_name='patient_appointments')
    dentist = models.ForeignKey(User, on_delete=models.CASCADE, related_name='dentist_appointments')
    service = models.ForeignKey(DentalService, on_delete=models.CASCADE, related_name='appointments')
    appointment_date = models.DateField()
    appointment_time = models.TimeField()
    problem_description = models.TextField(blank=True, null=True)
    attached_report = models.FileField(upload_to='patient_reports/', blank=True, null=True)
    status = models.CharField(max_length=30, choices=Status.choices, default=Status.PENDING)
    
    # Audit & Reschedule Tracking
    original_date = models.DateField(blank=True, null=True)
    original_time = models.TimeField(blank=True, null=True)
    reschedule_count = models.PositiveIntegerField(default=0)
    reschedule_reason = models.TextField(blank=True, null=True)

    # Treatment Timing
    treatment_started_at = models.DateTimeField(blank=True, null=True)
    treatment_completed_at = models.DateTimeField(blank=True, null=True)
    delay_notification_sent = models.BooleanField(default=False)
    expected_appointment_time = models.TimeField(blank=True, null=True)
    delay_notification_sent_at = models.DateTimeField(blank=True, null=True)
    early_completion_offered = models.BooleanField(default=False)

    # Emergency, Reminders & Gateway
    is_emergency = models.BooleanField(default=False)
    reminder_sent = models.BooleanField(default=False)
    reminder_sent_at = models.DateTimeField(blank=True, null=True)
    razorpay_order_id = models.CharField(max_length=100, blank=True, null=True)
    appointment_type = models.CharField(max_length=20, default='Standard', choices=[('Standard', 'Standard'), ('Emergency', 'Emergency')])

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-appointment_date', '-appointment_time']

    def __str__(self):
        return f"Appt #{self.id} - {self.patient.get_full_name()} with Dr. {self.dentist.get_full_name()} on {self.appointment_date}"


class Payment(models.Model):
    class Method(models.TextChoices):
        CARD = 'Card', 'Credit / Debit Card'
        UPI = 'UPI', 'UPI Instant Pay'
        NETBANKING = 'NetBanking', 'Net Banking'
        CASH = 'Cash', 'Cash at Desk'

    class Status(models.TextChoices):
        PENDING = 'Pending', 'Pending'
        COMPLETED = 'Completed', 'Completed'
        REFUNDED = 'Refunded', 'Refunded'
        FAILED = 'Failed', 'Failed'

    appointment = models.OneToOneField(Appointment, on_delete=models.CASCADE, related_name='payment')
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    payment_method = models.CharField(max_length=20, choices=Method.choices, default=Method.CARD)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.COMPLETED)
    transaction_id = models.CharField(max_length=100, unique=True, blank=True)
    invoice_number = models.CharField(max_length=50, unique=True, blank=True)
    razorpay_payment_id = models.CharField(max_length=100, blank=True, null=True)
    razorpay_signature = models.CharField(max_length=255, blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def save(self, *args, **kwargs):
        if not self.transaction_id:
            self.transaction_id = f"TXN-{uuid.uuid4().hex[:10].upper()}"
        if not self.invoice_number:
            self.invoice_number = f"INV-{uuid.uuid4().hex[:8].upper()}"
        super().save(*args, **kwargs)

    def __str__(self):
        return f"Invoice {self.invoice_number} - ${self.amount} ({self.status})"


class Prescription(models.Model):
    appointment = models.OneToOneField(Appointment, on_delete=models.CASCADE, related_name='prescription')
    diagnosis = models.TextField()
    medicines = models.TextField(help_text="Format: Medicine Name - Dosage - Duration")
    advice = models.TextField(blank=True, null=True)
    follow_up_date = models.DateField(blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Prescription for Appt #{self.appointment.id}"


class MedicalRecord(models.Model):
    patient = models.ForeignKey(User, on_delete=models.CASCADE, related_name='medical_records')
    dentist = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name='uploaded_records')
    title = models.CharField(max_length=200)
    document_file = models.FileField(upload_to='medical_records/')
    notes = models.TextField(blank=True, null=True)
    uploaded_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.title} ({self.patient.get_full_name()})"


class Review(models.Model):
    patient = models.ForeignKey(User, on_delete=models.CASCADE, related_name='reviews_written')
    dentist = models.ForeignKey(User, on_delete=models.CASCADE, related_name='reviews_received')
    appointment = models.OneToOneField(Appointment, on_delete=models.SET_NULL, null=True, blank=True, related_name='review')
    rating = models.PositiveIntegerField(validators=[MinValueValidator(1), MaxValueValidator(5)])
    comment = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Review by {self.patient.username} for Dr. {self.dentist.username} ({self.rating}★)"


class Notification(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='notifications')
    title = models.CharField(max_length=150)
    message = models.TextField()
    is_read = models.BooleanField(default=False)
    notification_type = models.CharField(max_length=50, default='info')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"Notification for {self.user.username}: {self.title}"


class EmergencyUnavailability(models.Model):
    dentist = models.ForeignKey(User, on_delete=models.CASCADE, related_name='emergency_unavailabilities')
    start_datetime = models.DateTimeField()
    end_datetime = models.DateTimeField()
    reason = models.TextField(blank=True, null=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"Emergency Unavailability: Dr. {self.dentist.get_full_name()} ({self.start_datetime} - {self.end_datetime})"


class EmailLog(models.Model):
    recipient = models.EmailField()
    subject = models.CharField(max_length=255, blank=True, null=True)
    email_type = models.CharField(max_length=100)
    appointment = models.ForeignKey(Appointment, on_delete=models.SET_NULL, null=True, blank=True, related_name='email_logs')
    status = models.CharField(max_length=20, choices=[('Sent', 'Sent'), ('Failed', 'Failed')], default='Sent')
    sent_at = models.DateTimeField(auto_now_add=True)
    error_message = models.TextField(blank=True, null=True)

    class Meta:
        ordering = ['-sent_at']

    def __str__(self):
        return f"Email to {self.recipient} [{self.email_type}] - {self.status}"


class Waitlist(models.Model):
    patient = models.ForeignKey(User, on_delete=models.CASCADE, related_name='waitlist_entries')
    dentist = models.ForeignKey(User, on_delete=models.CASCADE, related_name='waitlisted_patients')
    service = models.ForeignKey(DentalService, on_delete=models.CASCADE)
    desired_date = models.DateField()
    is_notified = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Waitlist: {self.patient.get_full_name()} for Dr. {self.dentist.get_full_name()} on {self.desired_date}"


class BlogPost(models.Model):
    title = models.CharField(max_length=200)
    slug = models.SlugField(max_length=220, unique=True, blank=True)
    author = models.ForeignKey(User, on_delete=models.CASCADE)
    content = models.TextField()
    summary = models.CharField(max_length=300)
    image_url = models.CharField(max_length=500, blank=True, null=True)
    tags = models.CharField(max_length=100, default='Dental Health, Care')
    created_at = models.DateTimeField(auto_now_add=True)

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.title)
        super().save(*args, **kwargs)

    def __str__(self):
        return self.title


class FAQ(models.Model):
    category = models.CharField(max_length=100, default='General')
    question = models.CharField(max_length=255)
    answer = models.TextField()

    def __str__(self):
        return self.question


class ContactMessage(models.Model):
    name = models.CharField(max_length=100)
    email = models.EmailField()
    phone = models.CharField(max_length=20, blank=True, null=True)
    subject = models.CharField(max_length=150)
    message = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)
    is_resolved = models.BooleanField(default=False)

    def __str__(self):
        return f"Message from {self.name} - {self.subject}"


class GalleryItem(models.Model):
    title = models.CharField(max_length=100)
    category = models.CharField(max_length=50, default='Clinic')
    image_url = models.CharField(max_length=500)
    caption = models.CharField(max_length=200, blank=True, null=True)

    def __str__(self):
        return self.title

