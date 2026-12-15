import csv
import json
import datetime
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth import login, logout, authenticate
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.http import JsonResponse, HttpResponse, request
from django.db.models import Q, Count, Sum, Avg
from django.utils import timezone
from django.conf import settings
from django.views.decorators.csrf import csrf_exempt
from django.urls import reverse
import razorpay

from .models import (
    User, Department, DentistProfile, PatientProfile, DentalService,
    Appointment, Payment, Prescription, MedicalRecord, Review,
    Notification, BlogPost, FAQ, ContactMessage, GalleryItem,
    EmergencyUnavailability, EmailLog, Waitlist
)
from .forms import (
    PatientRegistrationForm, CustomLoginForm, ProfileUpdateForm,
    AppointmentBookingForm, PrescriptionForm, MedicalRecordForm,
    ReviewForm, ContactForm, ServiceForm, EmergencyUnavailabilityForm
)
from .utils import (
    send_logged_email,
    verify_razorpay_signature,
    calculate_dentist_score,
    check_and_notify_waitlist,
    generate_receipt_pdf,
    generate_invoice_pdf,
    generate_prescription_pdf
)



# --- PUBLIC & MARKETING VIEWS ---

def home(request):
    services = DentalService.objects.all()[:6]
    dentists = DentistProfile.objects.select_related('user', 'department').all()[:4]
    testimonials = Review.objects.select_related('patient', 'dentist').order_by('-created_at')[:6]
    faqs = FAQ.objects.all()[:6]
    blogs = BlogPost.objects.order_by('-created_at')[:3]
    gallery = GalleryItem.objects.all()[:6]

    stats = {
        'happy_patients': User.objects.filter(role=User.Role.PATIENT).count() + 1250,
        'expert_dentists': DentistProfile.objects.count() + 15,
        'successful_procedures': Appointment.objects.filter(status='Completed').count() + 4800,
        'clinic_rating': 4.9,
    }

    context = {
        'services': services,
        'dentists': dentists,
        'testimonials': testimonials,
        'faqs': faqs,
        'blogs': blogs,
        'gallery': gallery,
        'stats': stats,
    }
    return render(request, 'home.html', context)


def about(request):
    dentists = DentistProfile.objects.select_related('user', 'department').all()
    context = {'dentists': dentists}
    return render(request, 'about.html', context)


def services_list(request):
    query = request.GET.get('q', '')
    dept_slug = request.GET.get('dept', '')

    services = DentalService.objects.select_related('department').all()
    departments = Department.objects.all()

    if query:
        services = services.filter(Q(name__icontains=query) | Q(short_description__icontains=query))
    if dept_slug:
        services = services.filter(department__slug=dept_slug)

    context = {
        'services': services,
        'departments': departments,
        'query': query,
        'selected_dept': dept_slug,
    }
    return render(request, 'services.html', context)


def service_detail(request, service_id):
    service = get_object_or_404(DentalService, id=service_id)
    related_services = DentalService.objects.filter(department=service.department).exclude(id=service.id)[:3]
    context = {
        'service': service,
        'related_services': related_services,
    }
    return render(request, 'service_detail.html', context)


def dentists_list(request):
    """
    FEATURE 6 & 7: Dentist list with smart priority sorting (Highest Rating, Lowest Fee, Best Doctor, Nearest Doctor)
    and emergency filtering.
    """
    dept_id = request.GET.get('dept', '')
    gender = request.GET.get('gender', '')
    query = request.GET.get('q', '')
    sort = request.GET.get('sort', '')
    emergency_only = request.GET.get('emergency', '') == 'true'

    dentists = DentistProfile.objects.select_related('user', 'department').all()
    departments = Department.objects.all()

    if query:
        dentists = dentists.filter(Q(user__first_name__icontains=query) | Q(user__last_name__icontains=query) | Q(qualification__icontains=query))
    if dept_id:
        dentists = dentists.filter(department_id=dept_id)
    if gender:
        dentists = dentists.filter(user__gender=gender)
    if emergency_only:
        dentists = dentists.filter(accepts_emergency=True)

    dentist_list = list(dentists)

    now = timezone.now()
    active_unavailabilities = EmergencyUnavailability.objects.filter(
        is_active=True,
        end_datetime__gte=now
    )
    unavailable_dentist_ids = set(active_unavailabilities.values_list('dentist_id', flat=True))

    # Attach score, location metadata & availability status
    patient_profile = None
    if request.user.is_authenticated and hasattr(request.user, 'patient_profile'):
        patient_profile = request.user.patient_profile

    for d in dentist_list:
        d.best_score = calculate_dentist_score(d)
        d.is_nearest = False
        d.active_leave = active_unavailabilities.filter(dentist=d.user).first()
        d.is_currently_unavailable = d.user.id in unavailable_dentist_ids
        if patient_profile:
            if (d.area and patient_profile.area and d.area.lower() == patient_profile.area.lower()) or \
               (d.city and patient_profile.city and d.city.lower() == patient_profile.city.lower()):
                d.is_nearest = True

    # Apply Priority Sort
    if sort == 'rating':
        dentist_list.sort(key=lambda x: float(x.rating or 0.0), reverse=True)
    elif sort == 'fee_asc':
        dentist_list.sort(key=lambda x: float(x.consultation_fee or 0.0))
    elif sort == 'best_doctor':
        dentist_list.sort(key=lambda x: x.best_score, reverse=True)
    elif sort == 'nearest' and patient_profile:
        dentist_list.sort(key=lambda x: (not x.is_nearest, -x.best_score))

    context = {
        'dentists': dentist_list,
        'departments': departments,
        'query': query,
        'selected_dept': dept_id,
        'selected_gender': gender,
        'selected_sort': sort,
        'emergency_only': emergency_only,
    }
    return render(request, 'dentists.html', context)


def dentist_detail(request, dentist_id):
    dentist = get_object_or_404(DentistProfile, id=dentist_id)
    reviews = Review.objects.filter(dentist=dentist.user).select_related('patient').order_by('-created_at')
    
    now = timezone.now()
    active_leave = EmergencyUnavailability.objects.filter(
        dentist=dentist.user,
        is_active=True,
        end_datetime__gte=now
    ).first()

    dentist.active_leave = active_leave
    dentist.is_currently_unavailable = active_leave is not None

    context = {
        'dentist': dentist,
        'reviews': reviews,
        'active_leave': active_leave,
        'is_currently_unavailable': dentist.is_currently_unavailable,
    }
    return render(request, 'dentist_detail.html', context)


def faq_view(request):
    faqs = FAQ.objects.all()
    context = {'faqs': faqs}
    return render(request, 'faq.html', context)


def blog_list(request):
    blogs = BlogPost.objects.select_related('author').order_by('-created_at')
    context = {'blogs': blogs}
    return render(request, 'blog.html', context)


def blog_detail(request, slug):
    blog = get_object_or_404(BlogPost, slug=slug)
    recent_blogs = BlogPost.objects.exclude(id=blog.id).order_by('-created_at')[:4]
    context = {'blog': blog, 'recent_blogs': recent_blogs}
    return render(request, 'blog_detail.html', context)


def contact_view(request):
    if request.method == 'POST':
        form = ContactForm(request.POST)
        if form.is_valid():
            form.save()
            messages.success(request, "Thank you! Your message has been received. Our team will contact you shortly.")
            return redirect('contact')
    else:
        form = ContactForm()
    return render(request, 'contact.html', {'form': form})


# --- AUTHENTICATION VIEWS ---

def register_patient(request):
    if request.user.is_authenticated:
        return redirect('dashboard')

    if request.method == 'POST':
        form = PatientRegistrationForm(request.POST)
        if form.is_valid():
            user = form.save()
            login(request, user)
            messages.success(request, f"Welcome to SmileDental, {user.first_name}! Your patient account has been created.")
            return redirect('patient_dashboard')
        else:
            messages.error(request, "Please correct the errors in the registration form.")
    else:
        form = PatientRegistrationForm()

    return render(request, 'auth/register.html', {'form': form})


def user_login(request):
    if request.user.is_authenticated:
        return redirect('dashboard')

    if request.method == 'POST':
        form = CustomLoginForm(request, data=request.POST)
        if form.is_valid():
            user = form.get_user()
            login(request, user)
            messages.success(request, f"Welcome back, {user.get_full_name() or user.username}!")
            return redirect('dashboard')
        else:
            messages.error(request, "Invalid username or password.")
    else:
        form = CustomLoginForm()

    return render(request, 'auth/login.html', {'form': form})


def user_logout(request):
    logout(request)
    messages.info(request, "You have been logged out.")
    return redirect('home')


@login_required
def dashboard_redirect(request):
    if request.user.is_admin_user():
        return redirect('admin_dashboard')
    elif request.user.is_dentist():
        return redirect('dentist_dashboard')
    else:
        return redirect('patient_dashboard')


# --- APPOINTMENT BOOKING WIZARD & AJAX SLOTS ---

@login_required
def book_appointment(request):
    selected_service_id = request.GET.get('service')
    selected_dentist_id = request.GET.get('dentist')
    is_emergency = request.GET.get('emergency') == 'true'

    if request.method == 'POST':
        service_id = request.POST.get('service')
        dentist_id = request.POST.get('dentist')
        appt_date_str = request.POST.get('appointment_date')
        appt_time_str = request.POST.get('appointment_time')
        problem_desc = request.POST.get('problem_description', '')
        payment_method = request.POST.get('payment_method', 'Card')
        attached_report = request.FILES.get('attached_report')
        is_emerg = request.POST.get('is_emergency') == 'true'

        if not all([service_id, dentist_id, appt_date_str, appt_time_str]):
            messages.error(request, "Please complete all required fields (Service, Dentist, Date, and Time Slot).")
            return redirect('book_appointment')

        try:
            service = DentalService.objects.get(id=service_id)
            dentist_user = User.objects.get(id=dentist_id, role=User.Role.DENTIST)
            appt_date = datetime.datetime.strptime(appt_date_str, '%Y-%m-%d').date()
            appt_time = datetime.datetime.strptime(appt_time_str, '%H:%M').time()

            # FEATURE 14: Backend Double Booking Prevention
            existing = Appointment.objects.filter(
                dentist=dentist_user,
                appointment_date=appt_date,
                appointment_time=appt_time,
                status__in=['Pending', 'Confirmed', 'Rescheduled', 'In Progress']
            ).exists()

            if existing:
                messages.error(request, "Selected slot has already been booked. Please pick another available time slot.")
                return redirect('book_appointment')

            # Create Appointment
            appointment = Appointment.objects.create(
                patient=request.user,
                dentist=dentist_user,
                service=service,
                appointment_date=appt_date,
                appointment_time=appt_time,
                problem_description=problem_desc,
                attached_report=attached_report,
                status=Appointment.Status.CONFIRMED if payment_method == 'Cash' else Appointment.Status.PENDING,
                is_emergency=is_emerg,
                appointment_type='Emergency' if is_emerg else 'Standard'
            )

            # Create Payment record
            payment = Payment.objects.create(
                appointment=appointment,
                amount=service.price,
                payment_method=payment_method,
                status=Payment.Status.COMPLETED if payment_method == 'Cash' else Payment.Status.PENDING
            )

            # Send Confirmation Email & Notifications
            subj = f"Booking Received - Appt #{appointment.id}"
            body = f"Hello {request.user.get_full_name()},\n\nYour appointment with Dr. {dentist_user.get_full_name()} for {service.name} is booked for {appt_date_str} at {appt_time_str}."
            send_logged_email(subj, body, [request.user.email], 'Booking Confirmation', appointment=appointment)
                        # Send Payment Receipt for Cash Payment
            if payment_method == 'Cash' and payment.status == Payment.Status.COMPLETED:

                receipt_pdf = generate_receipt_pdf(appointment)

                if receipt_pdf:
                    receipt_attachment = {
                        'filename': f'Receipt_{payment.invoice_number}.pdf',
                        'content': receipt_pdf,
                        'mimetype': 'application/pdf'
                    }

                    receipt_subject = f"Payment Receipt - Invoice {payment.invoice_number}"

                    receipt_body = f"""
Hello {request.user.get_full_name()},

Thank you for your payment.

Your payment receipt is attached to this email.

Invoice Number: {payment.invoice_number}
Transaction ID: {payment.transaction_id}
Amount: Rs. {payment.amount}
Payment Method: {payment.payment_method}
Payment Status: {payment.status}

Appointment ID: #{appointment.id}

Thank you for choosing SmileDental.
"""

                    send_logged_email(
                        receipt_subject,
                        receipt_body,
                        [request.user.email],
                        'Payment Receipt',
                        appointment=appointment,
                        attachment=receipt_attachment
                    )

            Notification.objects.create(
                user=request.user,
                title="Appointment Booked!",
                message=f"Your appointment with Dr. {dentist_user.get_full_name()} is confirmed for {appt_date_str} at {appt_time_str}.",
                notification_type="success"
            )

            Notification.objects.create(
                user=dentist_user,
                title="New Booking Received",
                message=f"New {'EMERGENCY ' if is_emerg else ''}appointment with patient {request.user.get_full_name()} on {appt_date_str} at {appt_time_str}.",
                notification_type="warning" if is_emerg else "info"
            )

            messages.success(request, "Your appointment has been successfully created!")
            return redirect('appointment_success', appointment_id=appointment.id)

        except Exception as e:
            messages.error(request, f"Error booking appointment: {str(e)}")
            return redirect('book_appointment')

    services = DentalService.objects.select_related('department').all()
    dentists_qs = DentistProfile.objects.select_related('user', 'department').all()

    if is_emergency:
        dentists_qs = dentists_qs.filter(accepts_emergency=True)

    dentists_list_objs = list(dentists_qs)
    patient_profile = getattr(request.user, 'patient_profile', None)

    now = timezone.now()
    active_unavailabilities = EmergencyUnavailability.objects.filter(
        is_active=True,
        end_datetime__gte=now
    )
    unavailable_dentist_ids = set(active_unavailabilities.values_list('dentist_id', flat=True))

    for d in dentists_list_objs:
        d.best_score = calculate_dentist_score(d)
        d.is_nearest = False
        d.active_leave = active_unavailabilities.filter(dentist=d.user).first()
        d.is_currently_unavailable = d.user.id in unavailable_dentist_ids
        if patient_profile:
            if (d.area and patient_profile.area and d.area.lower() == patient_profile.area.lower()) or \
               (d.city and patient_profile.city and d.city.lower() == patient_profile.city.lower()):
                d.is_nearest = True

    context = {
        'services': services,
        'dentists': dentists_list_objs,
        'selected_service_id': int(selected_service_id) if selected_service_id and selected_service_id.isdigit() else None,
        'selected_dentist_id': int(selected_dentist_id) if selected_dentist_id and selected_dentist_id.isdigit() else None,
        'is_emergency': is_emergency,
        'razorpay_key_id': getattr(settings, 'RAZORPAY_KEY_ID', 'rzp_test_key_12345'),
    }
    return render(request, 'booking/book_appointment.html', context)


def get_available_slots(request):
    """AJAX JSON view to generate available time slots for a dentist on a specific date, checking bookings & emergency unavailability."""
    dentist_user_id = request.GET.get('dentist_id')
    date_str = request.GET.get('date')
    is_emergency = request.GET.get('emergency') == 'true'

    if not dentist_user_id or not date_str:
        return JsonResponse({'slots': [], 'error': 'Missing parameters'}, status=400)

    try:
        dentist_profile = DentistProfile.objects.get(user_id=dentist_user_id)
        selected_date = datetime.datetime.strptime(date_str, '%Y-%m-%d').date()

        # Check day of week
        weekday_name = selected_date.strftime('%A')
        available_days_list = [d.strip() for d in dentist_profile.available_days.split(',')]

        if weekday_name not in available_days_list and not is_emergency:
            return JsonResponse({
                'slots': [],
                'message': f"Dr. {dentist_profile.user.get_full_name()} is not available on {weekday_name}s."
            })

        # Fetch existing booked slots
        booked_times = list(Appointment.objects.filter(
            dentist_id=dentist_user_id,
            appointment_date=selected_date,
            status__in=['Pending', 'Confirmed', 'Rescheduled', 'In Progress']
        ).values_list('appointment_time', flat=True))

        # Check emergency unavailability for this dentist
        unavailabilities = EmergencyUnavailability.objects.filter(
            dentist_id=dentist_user_id,
            is_active=True
        )

        slots = []
        current_time = datetime.datetime.combine(selected_date, dentist_profile.start_time)
        end_dt = datetime.datetime.combine(selected_date, dentist_profile.end_time)
        slot_delta = datetime.timedelta(minutes=dentist_profile.slot_duration_minutes)

        while current_time + slot_delta <= end_dt:
            t_obj = current_time.time()
            time_formatted_display = current_time.strftime('%I:%M %p')
            time_formatted_value = current_time.strftime('%H:%M')

            is_booked = t_obj in booked_times

            is_emergency_blocked = False
            for eu in unavailabilities:
                eu_start = eu.start_datetime.replace(tzinfo=None) if timezone.is_aware(eu.start_datetime) else eu.start_datetime
                eu_end = eu.end_datetime.replace(tzinfo=None) if timezone.is_aware(eu.end_datetime) else eu.end_datetime
                if eu_start <= current_time <= eu_end:
                    is_emergency_blocked = True
                    break

            is_avail = not is_booked and not is_emergency_blocked

            slots.append({
                'display': time_formatted_display,
                'value': time_formatted_value,
                'is_available': is_avail,
                'reason': 'Emergency Unavailable' if is_emergency_blocked else ('Occupied' if is_booked else 'Available')
            })
            current_time += slot_delta

        return JsonResponse({'slots': slots, 'message': 'Success'})

    except DentistProfile.DoesNotExist:
        return JsonResponse({'slots': [], 'error': 'Dentist profile not found'}, status=404)
    except Exception as e:
        return JsonResponse({'slots': [], 'error': str(e)}, status=500)


@login_required
def appointment_success(request, appointment_id):
    appointment = get_object_or_404(Appointment, id=appointment_id, patient=request.user)
    payment = getattr(appointment, 'payment', None)
    context = {
        'appointment': appointment,
        'payment': payment,
    }
    return render(request, 'booking/appointment_success.html', context)


# --- DASHBOARDS ---

@login_required
def patient_dashboard(request):
    if not request.user.is_patient():
        return redirect('dashboard')

    patient_profile, _ = PatientProfile.objects.get_or_create(user=request.user)

    appointments = Appointment.objects.filter(patient=request.user).select_related('dentist', 'service', 'payment', 'prescription')
    upcoming_appointments = appointments.filter(status__in=['Pending', 'Confirmed', 'Rescheduled', 'Reschedule Required', 'In Progress']).order_by('appointment_date', 'appointment_time')
    past_appointments = appointments.filter(status__in=['Completed', 'Cancelled', 'Rejected', 'No Show', 'Failed']).order_by('-appointment_date')

    payments = Payment.objects.filter(appointment__patient=request.user).select_related('appointment')
    medical_records = MedicalRecord.objects.filter(patient=request.user)
    notifications = Notification.objects.filter(user=request.user)[:15]
    unread_notifications_count = Notification.objects.filter(user=request.user, is_read=False).count()

    stats = {
        'upcoming': upcoming_appointments.count(),
        'completed': appointments.filter(status='Completed').count(),
        'cancelled': appointments.filter(status='Cancelled').count(),
        'reschedule_required': appointments.filter(status='Reschedule Required').count(),
        'reward_points': patient_profile.reward_points,
        'total_spent': payments.filter(status='Completed').aggregate(Sum('amount'))['amount__sum'] or 0.00,
    }

    if request.method == 'POST' and 'upload_record' in request.POST:
        record_form = MedicalRecordForm(request.POST, request.FILES)
        if record_form.is_valid():
            record = record_form.save(commit=False)
            record.patient = request.user
            record.save()
            messages.success(request, "Medical record uploaded successfully!")
            return redirect('patient_dashboard')
    else:
        record_form = MedicalRecordForm()

    context = {
        'patient_profile': patient_profile,
        'upcoming_appointments': upcoming_appointments,
        'past_appointments': past_appointments,
        'payments': payments,
        'medical_records': medical_records,
        'notifications': notifications,
        'unread_notifications_count': unread_notifications_count,
        'stats': stats,
        'record_form': record_form,
    }
    return render(request, 'dashboards/patient_dashboard.html', context)


@login_required
def dentist_dashboard(request):
    if not request.user.is_dentist():
        messages.error(request, "Access restricted to Dentist accounts.")
        return redirect('dashboard')

    dentist_profile = get_object_or_404(DentistProfile, user=request.user)

    today = timezone.now().date()
    today_appointments = Appointment.objects.filter(dentist=request.user, appointment_date=today).select_related('patient', 'service', 'payment').order_by('appointment_time')
    pending_appointments = Appointment.objects.filter(dentist=request.user, status='Pending').select_related('patient', 'service')
    upcoming_appointments = Appointment.objects.filter(dentist=request.user, appointment_date__gte=today).exclude(status__in=['Completed', 'Cancelled', 'Rejected']).select_related('patient', 'service')
    completed_appointments = Appointment.objects.filter(dentist=request.user, status='Completed').select_related('patient', 'service')
    emergency_unavailabilities = EmergencyUnavailability.objects.filter(dentist=request.user, is_active=True)[:5]

    # Live Queue breakdown
    live_queue = {
        'in_progress': today_appointments.filter(status='In Progress'),
        'waiting': today_appointments.filter(status__in=['Confirmed', 'Rescheduled', 'Pending']),
        'completed': today_appointments.filter(status='Completed'),
        'delayed': today_appointments.filter(delay_notification_sent=True),
    }

    stats = {
        'today_count': today_appointments.count(),
        'pending_count': pending_appointments.count(),
        'completed_count': completed_appointments.count(),
        'unique_patients': Appointment.objects.filter(dentist=request.user).values('patient').distinct().count(),
    }

    context = {
        'dentist_profile': dentist_profile,
        'today_appointments': today_appointments,
        'pending_appointments': pending_appointments,
        'upcoming_appointments': upcoming_appointments,
        'completed_appointments': completed_appointments,
        'emergency_unavailabilities': emergency_unavailabilities,
        'live_queue': live_queue,
        'stats': stats,
        'emergency_form': EmergencyUnavailabilityForm(),
    }
    return render(request, 'dashboards/dentist_dashboard.html', context)


@login_required
def admin_dashboard(request):
    if not request.user.is_admin_user():
        messages.error(request, "Access restricted to Administrators.")
        return redirect('dashboard')

    now = timezone.now()
    total_patients = User.objects.filter(role=User.Role.PATIENT).count()
    total_dentists = DentistProfile.objects.count()
    total_appointments = Appointment.objects.count()
    total_revenue = Payment.objects.filter(status='Completed').aggregate(Sum('amount'))['amount__sum'] or 0.00
    pending_payments = Payment.objects.filter(status='Pending').count()
    avg_rating = Review.objects.aggregate(Avg('rating'))['rating__avg'] or 4.9

    recent_appointments = Appointment.objects.select_related('patient', 'dentist', 'service').order_by('-created_at')[:10]
    recent_payments = Payment.objects.select_related('appointment__patient').order_by('-created_at')[:10]
    recent_users = User.objects.order_by('-date_joined')[:8]
    recent_emails = EmailLog.objects.select_related('appointment').order_by('-sent_at')[:10]

    service_stats = DentalService.objects.annotate(appt_count=Count('appointments')).order_by('-appt_count')[:5]
    all_dentists = DentistProfile.objects.select_related('user', 'department').all()

    # Query active emergency leave records
    active_unavailabilities = EmergencyUnavailability.objects.filter(
        is_active=True,
        end_datetime__gte=now
    ).select_related('dentist').order_by('-created_at')

    unavailable_dentist_ids = set(active_unavailabilities.values_list('dentist_id', flat=True))

    for d in all_dentists:
        d.active_leave = active_unavailabilities.filter(dentist=d.user).first()
        d.is_currently_unavailable = d.user.id in unavailable_dentist_ids

    unavailable_count = len(unavailable_dentist_ids)

    context = {
        'total_patients': total_patients,
        'total_dentists': total_dentists,
        'unavailable_dentists_count': unavailable_count,
        'total_appointments': total_appointments,
        'total_revenue': total_revenue,
        'pending_payments': pending_payments,
        'avg_rating': round(avg_rating, 1),
        'recent_appointments': recent_appointments,
        'recent_payments': recent_payments,
        'recent_users': recent_users,
        'recent_emails': recent_emails,
        'service_stats': service_stats,
        'all_dentists': all_dentists,
        'active_unavailabilities': active_unavailabilities,
        'emergency_form': EmergencyUnavailabilityForm(),
    }
    return render(request, 'dashboards/admin_dashboard.html', context)


# --- FEATURE 1: EMERGENCY UNAVAILABILITY & RESCHEDULING ---

@login_required
def toggle_emergency_unavailability(request):
    if not (request.user.is_dentist() or request.user.is_admin_user()):
        messages.error(request, "Unauthorized action.")
        return redirect('dashboard')

    if request.method == 'POST':
        start_str = request.POST.get('start_datetime')
        end_str = request.POST.get('end_datetime')
        reason = request.POST.get('reason', '')
        dentist_id = request.POST.get('dentist_id')

        if request.user.is_admin_user() and dentist_id:
            dentist_user = get_object_or_404(User, id=dentist_id, role=User.Role.DENTIST)
        else:
            dentist_user = request.user

        try:
            start_dt = datetime.datetime.strptime(start_str, '%Y-%m-%dT%H:%M')
            end_dt = datetime.datetime.strptime(end_str, '%Y-%m-%dT%H:%M')
            if timezone.is_naive(start_dt):
                start_dt = timezone.make_aware(start_dt)
            if timezone.is_naive(end_dt):
                end_dt = timezone.make_aware(end_dt)

            EmergencyUnavailability.objects.create(
                dentist=dentist_user,
                start_datetime=start_dt,
                end_datetime=end_dt,
                reason=reason,
                is_active=True
            )

            # Find affected appointments
            start_date = start_dt.date()
            end_date = end_dt.date()

            affected_appts = Appointment.objects.filter(
                dentist=dentist_user,
                appointment_date__gte=start_date,
                appointment_date__lte=end_date,
                status__in=['Pending', 'Confirmed']
            )

            affected_count = 0
            for appt in affected_appts:
                appt_dt = datetime.datetime.combine(appt.appointment_date, appt.appointment_time)
                if timezone.is_naive(appt_dt):
                    appt_dt = timezone.make_aware(appt_dt)

                if start_dt <= appt_dt <= end_dt:
                    appt.original_date = appt.appointment_date
                    appt.original_time = appt.appointment_time
                    appt.status = Appointment.Status.RESCHEDULE_REQUIRED
                    appt.reschedule_reason = reason
                    appt.reschedule_count += 1
                    appt.save()

                    subj = "Urgent: Reschedule Required for Your Dental Appointment"
                    msg = (
                        f"Hello {appt.patient.get_full_name()},\n\n"
                        f"Dr. {dentist_user.get_full_name()} has an emergency unavailability between {start_str} and {end_str}.\n"
                        f"Reason: {reason or 'Emergency Surgery/Medical Leave'}\n\n"
                        f"Your appointment scheduled for {appt.appointment_date} at {appt.appointment_time.strftime('%I:%M %p')} has been updated to RESCHEDULE REQUIRED.\n"
                        f"Please log in to your dashboard to pick a new date/time slot. Your existing payment is preserved, and no additional fees will be charged.\n\n"
                        f"SmileDental Team"
                    )
                    send_logged_email(subj, msg, [appt.patient.email], 'Emergency Reschedule Required', appointment=appt)

                    Notification.objects.create(
                        user=appt.patient,
                        title="Reschedule Required!",
                        message=f"Dr. {dentist_user.get_full_name()} is emergency unavailable. Please reschedule Appt #{appt.id}.",
                        notification_type="warning"
                    )
                    affected_count += 1

            messages.success(request, f"Emergency unavailability recorded! {affected_count} affected appointments marked for rescheduling.")
        except Exception as e:
            messages.error(request, f"Error saving emergency unavailability: {str(e)}")

    return redirect(request.META.get('HTTP_REFERER', 'dentist_dashboard'))


@login_required
def reschedule_appointment(request, appointment_id):
    appointment = get_object_or_404(Appointment, id=appointment_id)

    if not (request.user == appointment.patient or request.user.is_admin_user()):
        messages.error(request, "Unauthorized action.")
        return redirect('dashboard')

    # Reschedule limit (Feature 10: max 3)
    if appointment.reschedule_count >= 3:
        messages.error(request, "Maximum reschedule limit (3 attempts) reached for this appointment.")
        return redirect('patient_dashboard')

    if request.method == 'POST':
        new_date_str = request.POST.get('appointment_date')
        new_time_str = request.POST.get('appointment_time')

        if not new_date_str or not new_time_str:
            messages.error(request, "Please select both a new date and an available time slot.")
            return redirect('reschedule_appointment', appointment_id=appointment.id)

        try:
            new_date = datetime.datetime.strptime(new_date_str, '%Y-%m-%d').date()
            new_time = datetime.datetime.strptime(new_time_str, '%H:%M').time()

            # Prevent occupied slot
            occupied = Appointment.objects.filter(
                dentist=appointment.dentist,
                appointment_date=new_date,
                appointment_time=new_time,
                status__in=['Pending', 'Confirmed', 'Rescheduled', 'In Progress']
            ).exclude(id=appointment.id).exists()

            if occupied:
                messages.error(request, "Selected slot is already occupied. Please pick another slot.")
                return redirect('reschedule_appointment', appointment_id=appointment.id)

            old_date = appointment.appointment_date

            if not appointment.original_date:
                appointment.original_date = appointment.appointment_date
                appointment.original_time = appointment.appointment_time

            appointment.appointment_date = new_date
            appointment.appointment_time = new_time
            appointment.status = Appointment.Status.RESCHEDULED
            appointment.reschedule_count += 1
            appointment.save()

            subj = "Appointment Reschedule Confirmation"
            msg = (
                f"Hello {request.user.get_full_name()},\n\n"
                f"Your appointment with Dr. {appointment.dentist.get_full_name()} has been successfully rescheduled to {new_date_str} at {new_time_str}.\n"
                f"Your payment remains valid and confirmed."
            )
            send_logged_email(subj, msg, [request.user.email], 'Reschedule Confirmation', appointment=appointment)

            Notification.objects.create(
                user=request.user,
                title="Reschedule Confirmed",
                message=f"Appt #{appointment.id} moved to {new_date_str} at {new_time_str}.",
                notification_type="success"
            )

            Notification.objects.create(
                user=appointment.dentist,
                title="Patient Rescheduled Appointment",
                message=f"Patient {request.user.get_full_name()} rescheduled Appt #{appointment.id} to {new_date_str} at {new_time_str}.",
                notification_type="info"
            )

            # Check waitlist for old date
            check_and_notify_waitlist(appointment.dentist, old_date)

            messages.success(request, f"Appointment successfully rescheduled to {new_date_str} at {new_time_str}!")
            return redirect('patient_dashboard')
        except Exception as e:
            messages.error(request, f"Error rescheduling: {str(e)}")
            return redirect('reschedule_appointment', appointment_id=appointment.id)

    services = DentalService.objects.all()
    context = {
        'appointment': appointment,
        'dentist_profile': getattr(appointment.dentist, 'dentist_profile', None),
        'services': services,
    }
    return render(request, 'booking/reschedule_appointment.html', context)


# --- FEATURE 2: SMART TREATMENT TIMING ---

@login_required
def start_treatment(request, appointment_id):
    appointment = get_object_or_404(Appointment, id=appointment_id)
    if not (request.user == appointment.dentist or request.user.is_admin_user()):
        messages.error(request, "Unauthorized action.")
        return redirect('dashboard')

    appointment.treatment_started_at = timezone.now()
    appointment.status = Appointment.Status.IN_PROGRESS
    appointment.save()

    messages.success(request, f"Treatment started for {appointment.patient.get_full_name()} at {appointment.treatment_started_at.strftime('%I:%M %p')}.")
    return redirect(request.META.get('HTTP_REFERER', 'dentist_dashboard'))


@login_required
def complete_treatment(request, appointment_id):
    appointment = get_object_or_404(Appointment, id=appointment_id)
    if not (request.user == appointment.dentist or request.user.is_admin_user()):
        messages.error(request, "Unauthorized action.")
        return redirect('dashboard')

    now = timezone.now()
    appointment.treatment_completed_at = now
    appointment.status = Appointment.Status.COMPLETED
    appointment.save()

    # Award reward points (Feature 19)
    patient_profile = getattr(appointment.patient, 'patient_profile', None)
    if patient_profile:
        patient_profile.reward_points += 10
        patient_profile.save()

    # Send Treatment Completed Email
    treatment_subj = f"Treatment Completed - Appt #{appointment.id}"
    treatment_msg = (
        f"Hello {appointment.patient.get_full_name()},\n\n"
        f"Your treatment for {appointment.service.name} with Dr. {appointment.dentist.get_full_name()} "
        f"has been marked as COMPLETED on {appointment.appointment_date}.\n\n"
        f"10 Reward Points have been credited to your account!\n\n"
        f"Thank you for choosing SmileDental."
    )
    send_logged_email(
        treatment_subj,
        treatment_msg,
        [appointment.patient.email],
        'Treatment Completed',
        appointment=appointment
    )

    duration_mins = 30
    if appointment.treatment_started_at:
        duration_mins = max(1, int((now - appointment.treatment_started_at).total_seconds() / 60))

    expected_slot_mins = getattr(getattr(appointment.dentist, 'dentist_profile', None), 'slot_duration_minutes', 30)
    delay_mins = duration_mins - expected_slot_mins

    # Case A: DELAY
    if delay_mins >= 10:
        today = appointment.appointment_date
        next_appt = Appointment.objects.filter(
            dentist=appointment.dentist,
            appointment_date=today,
            appointment_time__gt=appointment.appointment_time,
            status__in=['Pending', 'Confirmed', 'Rescheduled'],
            delay_notification_sent=False
        ).order_by('appointment_time').first()

        if next_appt:
            orig_dt = datetime.datetime.combine(today, next_appt.appointment_time)
            new_exp_dt = orig_dt + datetime.timedelta(minutes=delay_mins)
            next_appt.expected_appointment_time = new_exp_dt.time()
            next_appt.delay_notification_sent = True
            next_appt.delay_notification_sent_at = now
            next_appt.save()

            subj = "Appointment Delay Notification"
            msg = (
                f"Hello {next_appt.patient.get_full_name()},\n\n"
                f"Your appointment with Dr. {appointment.dentist.get_full_name()} for {next_appt.service.name} "
                f"may be delayed by approximately {delay_mins} minutes.\n\n"
                f"Original Appointment Time: {next_appt.appointment_time.strftime('%I:%M %p')}\n"
                f"Expected Appointment Time: {new_exp_dt.strftime('%I:%M %p')}\n\n"
                f"Thank you for your patience!\nSmileDental Team"
            )
            send_logged_email(subj, msg, [next_appt.patient.email], 'Delay Notification', appointment=next_appt)

            Notification.objects.create(
                user=next_appt.patient,
                title="Appointment Delay Notification",
                message=f"Your appointment with Dr. {appointment.dentist.get_full_name()} may be delayed by ~{delay_mins} mins. Expected time: {new_exp_dt.strftime('%I:%M %p')}.",
                notification_type="warning"
            )

    # Case B: EARLY COMPLETION
    elif duration_mins <= expected_slot_mins - 10:
        today = appointment.appointment_date
        next_appt = Appointment.objects.filter(
            dentist=appointment.dentist,
            appointment_date=today,
            appointment_time__gt=appointment.appointment_time,
            status__in=['Pending', 'Confirmed', 'Rescheduled'],
            early_completion_offered=False
        ).order_by('appointment_time').first()

        if next_appt:
            next_appt.early_completion_offered = True
            next_appt.save()

            early_avail_time = (now + datetime.timedelta(minutes=5)).strftime('%I:%M %p')
            subj = "Dentist Available Earlier Than Expected"
            msg = (
                f"Hello {next_appt.patient.get_full_name()},\n\n"
                f"Your dentist Dr. {appointment.dentist.get_full_name()} is available earlier than expected.\n"
                f"You may arrive earlier at approximately {early_avail_time} if convenient.\n\n"
                f"Note: This is optional. Your original appointment time ({next_appt.appointment_time.strftime('%I:%M %p')}) remains reserved for you."
            )
            send_logged_email(subj, msg, [next_appt.patient.email], 'Early Availability Notification', appointment=next_appt)

            Notification.objects.create(
                user=next_appt.patient,
                title="Dentist Available Earlier",
                message=f"Dr. {appointment.dentist.get_full_name()} is available earlier (~{early_avail_time}). Arrive early if convenient!",
                notification_type="info"
            )

    messages.success(request, f"Treatment completed for {appointment.patient.get_full_name()} (Actual Duration: {duration_mins} mins).")
    return redirect('add_prescription', appointment_id=appointment.id)


# --- FEATURE 5: RAZORPAY PAYMENT GATEWAY ENDPOINTS ---

@login_required
@csrf_exempt
def create_razorpay_order(request):
    if request.method != 'POST':
        return JsonResponse({'error': 'POST required'}, status=405)

    try:
        data = json.loads(request.body.decode('utf-8'))
        service_id = data.get('service_id')
        dentist_id = data.get('dentist_id')
        appt_date_str = data.get('appointment_date')
        appt_time_str = data.get('appointment_time')
        problem_desc = data.get('problem_description', '')
        payment_method = data.get('payment_method', 'Card')
        is_emerg = data.get('is_emergency', False)

        service = DentalService.objects.get(id=service_id)
        dentist_user = User.objects.get(id=dentist_id, role=User.Role.DENTIST)
        appt_date = datetime.datetime.strptime(appt_date_str, '%Y-%m-%d').date()
        appt_time = datetime.datetime.strptime(appt_time_str, '%H:%M').time()

        # FEATURE 14: Double booking prevention
        existing = Appointment.objects.filter(
            dentist=dentist_user,
            appointment_date=appt_date,
            appointment_time=appt_time,
            status__in=['Confirmed', 'Pending', 'Rescheduled', 'In Progress']
        ).exists()

        if existing:
            return JsonResponse({'error': 'Selected time slot has already been booked. Please pick another slot.'}, status=400)

        appointment = Appointment.objects.create(
            patient=request.user,
            dentist=dentist_user,
            service=service,
            appointment_date=appt_date,
            appointment_time=appt_time,
            problem_description=problem_desc,
            status=Appointment.Status.PENDING,
            is_emergency=is_emerg,
            appointment_type='Emergency' if is_emerg else 'Standard'
        )

        payment = Payment.objects.create(
            appointment=appointment,
            amount=service.price,
            payment_method=payment_method,
            status=Payment.Status.PENDING
        )

        amount_in_paise = int(service.price * 100)
        key_id = getattr(settings, 'RAZORPAY_KEY_ID', 'rzp_test_key_12345')
        key_secret = getattr(settings, 'RAZORPAY_KEY_SECRET', 'rzp_test_secret_12345')

        client = razorpay.Client(auth=(key_id, key_secret))
        razorpay_order = client.order.create({
            'amount': amount_in_paise,
            'currency': 'INR',
            'receipt': payment.invoice_number,
            'payment_capture': '1'
        })

        appointment.razorpay_order_id = razorpay_order['id']
        appointment.save()

        return JsonResponse({
            'status': 'success',
            'order_id': razorpay_order['id'],
            'amount': amount_in_paise,
            'key': key_id,
            'appointment_id': appointment.id,
            'currency': 'INR'
        })
    except Exception as e:
        return JsonResponse({'error': str(e)}, status=500)


@login_required
@csrf_exempt
def verify_payment(request):
    if request.method != 'POST':
        return JsonResponse({'error': 'POST required'}, status=405)

    try:
        data = json.loads(request.body.decode('utf-8'))
        order_id = data.get('razorpay_order_id')
        payment_id = data.get('razorpay_payment_id')
        signature = data.get('razorpay_signature')
        appointment_id = data.get('appointment_id')

        appointment = get_object_or_404(Appointment, id=appointment_id, patient=request.user)
        payment = appointment.payment

        is_valid = verify_razorpay_signature(order_id, payment_id, signature)

        if is_valid:
            appointment.status = Appointment.Status.CONFIRMED
            appointment.save()

            payment.status = Payment.Status.COMPLETED
            payment.razorpay_payment_id = payment_id
            payment.razorpay_signature = signature
            payment.save()

            # Email Receipt
            subj = f"Booking & Payment Confirmation - Invoice #{payment.invoice_number}"
            msg = (
                f"Hello {request.user.get_full_name()},\n\n"
                f"Thank you for your payment! Your appointment for {appointment.service.name} with Dr. {appointment.dentist.get_full_name()} is confirmed.\n\n"
                f"Details:\n"
                f"- Appointment ID: #{appointment.id}\n"
                f"- Date: {appointment.appointment_date}\n"
                f"- Time: {appointment.appointment_time.strftime('%I:%M %p')}\n"
                f"- Amount Paid: ${payment.amount}\n"
                f"- Transaction ID: {payment.transaction_id}\n"
                f"- Invoice Number: {payment.invoice_number}\n\n"
                f"SmileDental Team"
            )
            send_logged_email(subj, msg, [request.user.email], 'Payment Success', appointment=appointment)

            Notification.objects.create(
                user=request.user,
                title="Payment Confirmed!",
                message=f"Appointment #{appointment.id} with Dr. {appointment.dentist.get_full_name()} confirmed.",
                notification_type="success"
            )

            Notification.objects.create(
                user=appointment.dentist,
                title="New Confirmed Booking",
                message=f"Patient {request.user.get_full_name()} paid for appointment on {appointment.appointment_date} at {appointment.appointment_time.strftime('%I:%M %p')}.",
                notification_type="info"
            )

            return JsonResponse({'status': 'success', 'redirect_url': f'/appointment/{appointment.id}/success/'})
        else:
            appointment.status = Appointment.Status.FAILED
            appointment.save()
            payment.status = Payment.Status.FAILED
            payment.save()
            return JsonResponse({'status': 'failed', 'error': 'Payment verification failed'}, status=400)
    except Exception as e:
        return JsonResponse({'error': str(e)}, status=500)


# --- FEATURE 7 & ADDITIONAL VIEWS ---

@login_required
def toggle_emergency_accept(request):
    """Dentist dashboard toggle to enable/disable accepting emergency appointments."""
    if not (request.user.is_dentist() or request.user.is_admin_user()):
        messages.error(request, "Unauthorized action.")
        return redirect('dashboard')

    dentist_profile = getattr(request.user, 'dentist_profile', None)
    if dentist_profile:
        dentist_profile.accepts_emergency = not dentist_profile.accepts_emergency
        dentist_profile.save()
        status_txt = "ENABLED" if dentist_profile.accepts_emergency else "DISABLED"
        messages.success(request, f"Emergency Appointments are now {status_txt}.")

    return redirect(request.META.get('HTTP_REFERER', 'dentist_dashboard'))


@login_required
@csrf_exempt
def join_waitlist(request):
    """Adds patient to waitlist for a specific dentist and date."""
    if request.method != 'POST':
        return JsonResponse({'error': 'POST required'}, status=405)

    try:
        data = json.loads(request.body.decode('utf-8'))
        dentist_id = data.get('dentist_id')
        service_id = data.get('service_id')
        date_str = data.get('desired_date')

        dentist_user = User.objects.get(id=dentist_id, role=User.Role.DENTIST)
        service = DentalService.objects.get(id=service_id)
        desired_date = datetime.datetime.strptime(date_str, '%Y-%m-%d').date()

        Waitlist.objects.create(
            patient=request.user,
            dentist=dentist_user,
            service=service,
            desired_date=desired_date
        )

        return JsonResponse({'status': 'success', 'message': f'You have joined the waitlist for Dr. {dentist_user.get_full_name()} on {date_str}.'})
    except Exception as e:
        return JsonResponse({'error': str(e)}, status=500)


@login_required
def mark_no_show(request, appointment_id):
    """Dentist or admin marks an appointment as NO SHOW."""
    appointment = get_object_or_404(Appointment, id=appointment_id)
    if not (request.user == appointment.dentist or request.user.is_admin_user()):
        messages.error(request, "Unauthorized action.")
        return redirect('dashboard')

    appointment.status = Appointment.Status.NO_SHOW
    appointment.save()

    patient_profile = getattr(appointment.patient, 'patient_profile', None)
    if patient_profile:
        patient_profile.no_show_count += 1
        patient_profile.save()

    messages.warning(request, f"Appointment #{appointment.id} marked as NO SHOW.")
    return redirect(request.META.get('HTTP_REFERER', 'dentist_dashboard'))


@login_required
def cancel_appointment(request, appointment_id):
    """Enforces cancellation policy window (e.g., max 24 hours prior)."""
    appointment = get_object_or_404(Appointment, id=appointment_id)

    if not (request.user == appointment.patient or request.user.is_admin_user() or request.user == appointment.dentist):
        messages.error(request, "Unauthorized action.")
        return redirect('dashboard')

    # FEATURE 9: Cancellation window rule (e.g. 24h prior)
    cancel_window_hours = getattr(settings, 'CANCELLATION_WINDOW_HOURS', 24)
    appt_dt = datetime.datetime.combine(appointment.appointment_date, appointment.appointment_time)
    if timezone.is_naive(appt_dt):
        appt_dt = timezone.make_aware(appt_dt)

    now = timezone.now()
    time_diff = (appt_dt - now).total_seconds() / 3600.0

    if time_diff < cancel_window_hours and not request.user.is_admin_user():
        messages.error(request, f"Appointments can only be cancelled at least {cancel_window_hours} hours prior to the scheduled time.")
        return redirect('patient_dashboard')

    old_date = appointment.appointment_date
    appointment.status = Appointment.Status.CANCELLED
    appointment.save()

    # Notify waitlist
    check_and_notify_waitlist(appointment.dentist, old_date)

    messages.success(request, f"Appointment #{appointment.id} has been cancelled.")
    return redirect(request.META.get('HTTP_REFERER', 'patient_dashboard'))


@login_required
@csrf_exempt
def mark_notification_read(request, notification_id):
    notification = get_object_or_404(Notification, id=notification_id, user=request.user)
    notification.is_read = True
    notification.save()
    unread_count = Notification.objects.filter(user=request.user, is_read=False).count()
    return JsonResponse({'status': 'success', 'unread_count': unread_count})


@login_required
@csrf_exempt
def mark_all_notifications_read(request):
    Notification.objects.filter(user=request.user, is_read=False).update(is_read=True)
    return JsonResponse({'status': 'success', 'unread_count': 0})


# --- EXISTING APPOINTMENT ACTIONS, PRESCRIPTIONS, INVOICES & REVIEWS ---

@login_required
def update_appointment_status(request, appointment_id):
    appointment = get_object_or_404(Appointment, id=appointment_id)

    if not (request.user.is_admin_user() or request.user == appointment.dentist or request.user == appointment.patient):
        messages.error(request, "Unauthorized action.")
        return redirect('dashboard')

    new_status = request.POST.get('status')
    if new_status in [choice[0] for choice in Appointment.Status.choices]:
        appointment.status = new_status
        appointment.save()

        Notification.objects.create(
            user=appointment.patient,
            title=f"Appointment Status: {new_status}",
            message=f"Your appointment #{appointment.id} for {appointment.service.name} is now {new_status}.",
            notification_type="warning" if new_status in ['Cancelled', 'Reschedule Required'] else "info"
        )
        messages.success(request, f"Appointment #{appointment.id} updated to '{new_status}'.")

    return redirect(request.META.get('HTTP_REFERER', 'dashboard'))


@login_required
def add_prescription(request, appointment_id):
    appointment = get_object_or_404(Appointment, id=appointment_id)

    if not (request.user.is_dentist() or request.user.is_admin_user()):
        messages.error(request, "Only dentists can create prescriptions.")
        return redirect('dashboard')

    prescription, created = Prescription.objects.get_or_create(appointment=appointment)

    if request.method == 'POST':
        form = PrescriptionForm(request.POST, instance=prescription)
        if form.is_valid():
            prescription = form.save()
            appointment.status = Appointment.Status.COMPLETED
            appointment.save()

            # Generate & email Prescription PDF
            rx_pdf = generate_prescription_pdf(prescription)
            rx_attachment = None
            if rx_pdf:
                rx_attachment = {
                    'filename': f"prescription_appt_{appointment.id}.pdf",
                    'content': rx_pdf,
                    'mimetype': 'application/pdf'
                }

            subj = f"Digital Prescription Issued - Appt #{appointment.id}"
            body = (
                f"Hello {appointment.patient.get_full_name()},\n\n"
                f"Dr. {request.user.get_full_name()} has issued your digital prescription for appointment #{appointment.id}.\n\n"
                f"Diagnosis: {prescription.diagnosis}\n"
                f"Medicines: {prescription.medicines}\n"
                f"Advice: {prescription.advice or 'N/A'}\n"
                f"Follow-up Date: {prescription.follow_up_date or 'N/A'}\n\n"
                f"Your digital prescription PDF is attached to this email.\n\n"
                f"Thank you for choosing SmileDental."
            )
            send_logged_email(
                subject=subj,
                message=body,
                recipient_list=[appointment.patient.email],
                email_type='Prescription PDF',
                appointment=appointment,
                attachment=rx_attachment
            )

            Notification.objects.create(
                user=appointment.patient,
                title="Prescription Issued",
                message=f"Dr. {request.user.get_full_name()} has added your digital prescription for appointment #{appointment.id}.",
                notification_type="success"
            )
            messages.success(request, "Prescription saved and appointment marked as Completed!")
            return redirect('dentist_dashboard')
    else:
        form = PrescriptionForm(instance=prescription)

    context = {
        'appointment': appointment,
        'form': form,
    }
    return render(request, 'booking/add_prescription.html', context)


@login_required
def view_prescription(request, appointment_id):
    appointment = get_object_or_404(Appointment, id=appointment_id)
    prescription = get_object_or_404(Prescription, appointment=appointment)

    if not (request.user == appointment.patient or request.user == appointment.dentist or request.user.is_admin_user()):
        messages.error(request, "Unauthorized view.")
        return redirect('dashboard')

    return render(request, 'booking/view_prescription.html', {'appointment': appointment, 'prescription': prescription})


@login_required
def download_invoice(request, appointment_id):
    """FEATURE 4: Generate receipt/invoice with view, download, print options."""
    appointment = get_object_or_404(Appointment, id=appointment_id)
    payment = get_object_or_404(Payment, appointment=appointment)

    if not (request.user == appointment.patient or request.user.is_admin_user() or request.user == appointment.dentist):
        messages.error(request, "Unauthorized invoice access.")
        return redirect('dashboard')

    context = {
        'appointment': appointment,
        'payment': payment,
        'print_mode': request.GET.get('print') == 'true'
    }
    return render(request, 'booking/invoice.html', context)


@login_required
def export_appointments_csv(request):
    if not request.user.is_admin_user():
        return HttpResponse("Unauthorized", status=403)

    response = HttpResponse(content_type='text/csv')
    response['Content-Disposition'] = 'attachment; filename="dental_appointments_report.csv"'

    writer = csv.writer(response)
    writer.writerow(['ID', 'Patient Name', 'Dentist Name', 'Service', 'Date', 'Time', 'Fee', 'Status', 'Payment Method'])

    appointments = Appointment.objects.select_related('patient', 'dentist', 'service', 'payment').all()
    for appt in appointments:
        fee = appt.service.price if appt.service else 0
        pay_method = appt.payment.payment_method if hasattr(appt, 'payment') else 'N/A'
        writer.writerow([
            appt.id,
            appt.patient.get_full_name() or appt.patient.username,
            appt.dentist.get_full_name() or appt.dentist.username,
            appt.service.name,
            appt.appointment_date,
            appt.appointment_time,
            fee,
            appt.status,
            pay_method
        ])

    return response


@login_required
def submit_review(request, dentist_id):
    """FEATURE 18 & 19: Allow reviews only for completed appointments, prevent duplicate reviews, award reward points."""
    dentist_user = get_object_or_404(User, id=dentist_id, role=User.Role.DENTIST)

    # Check completed appointment
    completed_appt = Appointment.objects.filter(
        patient=request.user,
        dentist=dentist_user,
        status='Completed'
    ).first()

    if not completed_appt and not request.user.is_admin_user():
        messages.error(request, "You can only rate a dentist after completing an appointment with them.")
        return redirect('dentist_detail', dentist_id=getattr(dentist_user, 'dentist_profile').id)

    # Check duplicate review
    existing_review = Review.objects.filter(patient=request.user, dentist=dentist_user).exists()
    if existing_review:
        messages.error(request, "You have already submitted a review for this dentist.")
        return redirect('dentist_detail', dentist_id=getattr(dentist_user, 'dentist_profile').id)

    if request.method == 'POST':
        form = ReviewForm(request.POST)
        if form.is_valid():
            review = form.save(commit=False)
            review.patient = request.user
            review.dentist = dentist_user
            review.appointment = completed_appt
            review.save()

            # Recalculate dentist rating
            dentist_profile = getattr(dentist_user, 'dentist_profile', None)
            if dentist_profile:
                avg = Review.objects.filter(dentist=dentist_user).aggregate(Avg('rating'))['rating__avg']
                if avg:
                    dentist_profile.rating = round(avg, 1)
                    dentist_profile.save()

            # Award review reward points (+5 points)
            patient_profile = getattr(request.user, 'patient_profile', None)
            if patient_profile:
                patient_profile.reward_points += 5
                patient_profile.save()

            messages.success(request, "Thank you for your feedback! (+5 reward points added to your account)")
            return redirect('dentist_detail', dentist_id=dentist_profile.id if dentist_profile else 1)
    return redirect('home')
from django.utils import timezone
from django.core.mail import send_mail
from datetime import timedelta


def send_appointment_reminders():
    """
    Send appointment reminder email 1 hour before appointment.
    Reminder is sent only once.
    """

    now = timezone.localtime()

    reminder_start = now
    reminder_end = now + timedelta(minutes=1)

    appointments = Appointment.objects.filter(
        appointment_date=now.date(),
        appointment_time__gte=reminder_start.time(),
        appointment_time__lt=reminder_end.time(),
        status__in=['Pending', 'Confirmed']
    ).select_related(
        'patient',
        'dentist',
        'service'
    )

    for appointment in appointments:

        # Already sent → don't send again
        if appointment.reminder_sent_at:
            continue

        patient = appointment.patient

        subject = "Appointment Reminder - SmileDental"

        body = f"""
Hello {patient.get_full_name()},

This is a reminder for your upcoming dental appointment.

Dentist: Dr. {appointment.dentist.get_full_name()}
Service: {appointment.service.name}
Date: {appointment.appointment_date}
Time: {appointment.appointment_time.strftime('%I:%M %p')}

Your appointment is scheduled in approximately 1 hour.

Please arrive 10-15 minutes before your appointment time.

Thank you for choosing SmileDental.
"""

        try:

            send_mail(
                subject,
                body,
                settings.EMAIL_HOST_USER,
                [patient.email],
                fail_silently=False
            )

            # Mark reminder as sent
            appointment.reminder_sent_at = timezone.now()
            appointment.save(update_fields=['reminder_sent_at'])

            print(
                f"REMINDER EMAIL SENT - Appointment #{appointment.id}"
            )

        except Exception as e:

            print(
                f"REMINDER EMAIL FAILED - Appointment #{appointment.id}: {e}"
            )