from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from .models import (
    User, Department, DentistProfile, PatientProfile, DentalService,
    Appointment, Payment, Prescription, MedicalRecord, Review,
    Notification, BlogPost, FAQ, ContactMessage, GalleryItem,
    EmergencyUnavailability, EmailLog, Waitlist
)


@admin.register(User)
class UserAdmin(BaseUserAdmin):
    list_display = ('username', 'email', 'first_name', 'last_name', 'role', 'phone', 'is_staff')
    list_filter = ('role', 'is_staff', 'is_active', 'gender')
    fieldsets = BaseUserAdmin.fieldsets + (
        ('Custom Medical Profile', {'fields': ('role', 'phone', 'gender', 'date_of_birth', 'profile_picture', 'address', 'bio')}),
    )
    add_fieldsets = BaseUserAdmin.add_fieldsets + (
        ('Custom Medical Profile', {'fields': ('role', 'phone', 'email', 'first_name', 'last_name')}),
    )


@admin.register(Department)
class DepartmentAdmin(admin.ModelAdmin):
    list_display = ('name', 'slug', 'icon_class')
    prepopulated_fields = {'slug': ('name',)}


@admin.register(DentistProfile)
class DentistProfileAdmin(admin.ModelAdmin):
    list_display = ('user', 'department', 'qualification', 'experience_years', 'consultation_fee', 'rating', 'accepts_emergency', 'area', 'city')
    list_filter = ('department', 'experience_years', 'accepts_emergency')
    search_fields = ('user__first_name', 'user__last_name', 'qualification', 'area', 'city')


@admin.register(PatientProfile)
class PatientProfileAdmin(admin.ModelAdmin):
    list_display = ('user', 'blood_group', 'emergency_contact', 'reward_points', 'no_show_count', 'area', 'city')
    search_fields = ('user__first_name', 'user__last_name', 'user__email', 'area', 'city')


@admin.register(DentalService)
class DentalServiceAdmin(admin.ModelAdmin):
    list_display = ('name', 'department', 'price', 'duration_minutes', 'is_popular')
    list_filter = ('department', 'is_popular')
    search_fields = ('name', 'short_description')


@admin.register(Appointment)
class AppointmentAdmin(admin.ModelAdmin):
    list_display = ('id', 'patient', 'dentist', 'service', 'appointment_date', 'appointment_time', 'status', 'appointment_type', 'is_emergency', 'reschedule_count')
    list_filter = ('status', 'appointment_type', 'is_emergency', 'appointment_date', 'service')
    search_fields = ('patient__first_name', 'patient__last_name', 'dentist__first_name', 'dentist__last_name')
    date_hierarchy = 'appointment_date'


@admin.register(Payment)
class PaymentAdmin(admin.ModelAdmin):
    list_display = ('invoice_number', 'transaction_id', 'appointment', 'amount', 'payment_method', 'status', 'created_at')
    list_filter = ('status', 'payment_method')
    search_fields = ('invoice_number', 'transaction_id', 'razorpay_payment_id')


@admin.register(Prescription)
class PrescriptionAdmin(admin.ModelAdmin):
    list_display = ('id', 'appointment', 'follow_up_date', 'created_at')


@admin.register(MedicalRecord)
class MedicalRecordAdmin(admin.ModelAdmin):
    list_display = ('title', 'patient', 'dentist', 'uploaded_at')


@admin.register(Review)
class ReviewAdmin(admin.ModelAdmin):
    list_display = ('patient', 'dentist', 'appointment', 'rating', 'created_at')
    list_filter = ('rating',)


@admin.register(Notification)
class NotificationAdmin(admin.ModelAdmin):
    list_display = ('user', 'title', 'is_read', 'notification_type', 'created_at')
    list_filter = ('is_read', 'notification_type')


@admin.register(EmergencyUnavailability)
class EmergencyUnavailabilityAdmin(admin.ModelAdmin):
    list_display = ('dentist', 'start_datetime', 'end_datetime', 'is_active', 'created_at')
    list_filter = ('is_active', 'start_datetime')
    search_fields = ('dentist__first_name', 'dentist__last_name', 'reason')


@admin.register(EmailLog)
class EmailLogAdmin(admin.ModelAdmin):
    list_display = ('recipient', 'subject', 'email_type', 'status', 'sent_at')
    list_filter = ('email_type', 'status')
    search_fields = ('recipient', 'subject', 'error_message')


@admin.register(Waitlist)
class WaitlistAdmin(admin.ModelAdmin):
    list_display = ('patient', 'dentist', 'service', 'desired_date', 'is_notified', 'created_at')
    list_filter = ('is_notified', 'desired_date')


@admin.register(BlogPost)
class BlogPostAdmin(admin.ModelAdmin):
    list_display = ('title', 'author', 'created_at')
    prepopulated_fields = {'slug': ('title',)}


@admin.register(FAQ)
class FAQAdmin(admin.ModelAdmin):
    list_display = ('question', 'category')
    list_filter = ('category',)


@admin.register(ContactMessage)
class ContactMessageAdmin(admin.ModelAdmin):
    list_display = ('name', 'email', 'subject', 'created_at', 'is_resolved')
    list_filter = ('is_resolved',)


@admin.register(GalleryItem)
class GalleryItemAdmin(admin.ModelAdmin):
    list_display = ('title', 'category')

