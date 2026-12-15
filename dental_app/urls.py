from django.urls import path
from . import views

urlpatterns = [
    # Public & Marketing Pages
    path('', views.home, name='home'),
    path('about/', views.about, name='about'),
    path('services/', views.services_list, name='services'),
    path('services/<int:service_id>/', views.service_detail, name='service_detail'),
    path('dentists/', views.dentists_list, name='dentists'),
    path('dentists/<int:dentist_id>/', views.dentist_detail, name='dentist_detail'),
    path('faq/', views.faq_view, name='faq'),
    path('blog/', views.blog_list, name='blog'),
    path('blog/<slug:slug>/', views.blog_detail, name='blog_detail'),
    path('contact/', views.contact_view, name='contact'),

    # Auth URLs
    path('register/', views.register_patient, name='register'),
    path('login/', views.user_login, name='login'),
    path('logout/', views.user_logout, name='logout'),

    # Dashboard Routing
    path('dashboard/', views.dashboard_redirect, name='dashboard'),
    path('dashboard/patient/', views.patient_dashboard, name='patient_dashboard'),
    path('dashboard/dentist/', views.dentist_dashboard, name='dentist_dashboard'),
    path('dashboard/admin/', views.admin_dashboard, name='admin_dashboard'),

    # Appointment & AJAX Booking Flow
    path('book/', views.book_appointment, name='book_appointment'),
    path('api/get-available-slots/', views.get_available_slots, name='get_available_slots'),
    path('appointment/<int:appointment_id>/success/', views.appointment_success, name='appointment_success'),
    path('appointment/<int:appointment_id>/status/', views.update_appointment_status, name='update_appointment_status'),
    path('appointment/<int:appointment_id>/prescription/add/', views.add_prescription, name='add_prescription'),
    path('appointment/<int:appointment_id>/prescription/', views.view_prescription, name='view_prescription'),
    path('appointment/<int:appointment_id>/invoice/', views.download_invoice, name='download_invoice'),

    # Admin Reports & Reviews
    path('admin-panel/export-appointments/', views.export_appointments_csv, name='export_appointments_csv'),
    path('dentists/<int:dentist_id>/review/', views.submit_review, name='submit_review'),

    # Feature 1: Dentist Emergency Unavailable & Rescheduling
    path('dentist/emergency-unavailability/', views.toggle_emergency_unavailability, name='toggle_emergency_unavailability'),
    path('appointment/<int:appointment_id>/reschedule/', views.reschedule_appointment, name='reschedule_appointment'),

    # Feature 2: Smart Treatment Timing
    path('appointment/<int:appointment_id>/start-treatment/', views.start_treatment, name='start_treatment'),
    path('appointment/<int:appointment_id>/complete-treatment/', views.complete_treatment, name='complete_treatment'),

    # Feature 5: Razorpay Payment Gateway API
    path('api/create-razorpay-order/', views.create_razorpay_order, name='create_razorpay_order'),
    path('api/verify-payment/', views.verify_payment, name='verify_payment'),

    # Feature 7: Emergency Appointments Toggle
    path('dentist/toggle-emergency-accept/', views.toggle_emergency_accept, name='toggle_emergency_accept'),

    # Feature 9 - 20: Additional Feature Endpoints
    path('api/join-waitlist/', views.join_waitlist, name='join_waitlist'),
    path('appointment/<int:appointment_id>/no-show/', views.mark_no_show, name='mark_no_show'),
    path('appointment/<int:appointment_id>/cancel/', views.cancel_appointment, name='cancel_appointment'),
    path('api/notifications/<int:notification_id>/read/', views.mark_notification_read, name='mark_notification_read'),
    path('api/notifications/read-all/', views.mark_all_notifications_read, name='mark_all_notifications_read'),
]

