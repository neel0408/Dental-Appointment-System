import os
import django
import datetime

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'dental_project.settings')
django.setup()

from dental_app.models import (
    User, Department, DentistProfile, PatientProfile, DentalService,
    Appointment, Payment, Prescription, Review, FAQ, BlogPost, GalleryItem
)

def run_seed():
    print("Seeding Dental Booking System Data...")

    # 1. Create Departments
    dept_ortho, _ = Department.objects.get_or_create(
        name="Orthodontics",
        defaults={'description': 'Specialized in braces, invisible aligners, and jaw alignment.', 'icon_class': 'fas fa-teeth-open'}
    )
    dept_endo, _ = Department.objects.get_or_create(
        name="Endodontics",
        defaults={'description': 'Painless root canal treatments and nerve restorations.', 'icon_class': 'fas fa-file-medical-alt'}
    )
    dept_cosmetic, _ = Department.objects.get_or_create(
        name="Cosmetic Dentistry",
        defaults={'description': 'Laser teeth whitening, veneers, and smile makeover design.', 'icon_class': 'fas fa-sparkles'}
    )
    dept_peds, _ = Department.objects.get_or_create(
        name="Pediatric Dentistry",
        defaults={'description': 'Gentle, friendly dental care for children and teens.', 'icon_class': 'fas fa-child'}
    )
    dept_surgery, _ = Department.objects.get_or_create(
        name="Oral Surgery & Implants",
        defaults={'description': 'Wisdom tooth extraction, titanium implants, and bone grafting.', 'icon_class': 'fas fa-hospital-user'}
    )

    # 2. Create 12 Dental Services
    services_data = [
        ("Teeth Cleaning & Scaling", dept_cosmetic, "Deep plaque removal, tartar scaling, and stain polishing for a fresh mouth.", "Full mouth ultrasonic scaling to eliminate plaque, calculus, and surface stains. Includes fluoride application.", 30, 80.00, "fas fa-hand-sparkles", True),
        ("Laser Teeth Whitening", dept_cosmetic, "Instant whitening up to 8 shades lighter using advanced LED laser tech.", "Professional clinical tooth bleaching using LED laser light acceleration. Safe on tooth enamel with immediate results.", 45, 150.00, "fas fa-sun", True),
        ("Root Canal Therapy", dept_endo, "Painless root canal treatment to save infected or decaying teeth.", "Complete removal of infected nerve pulp, thorough canal disinfection, and bio-compatible gutta-percha filling.", 60, 350.00, "fas fa-shield-alt", True),
        ("Titanium Dental Implant", dept_surgery, "Permanent replacement for missing teeth with bio-compatible titanium post.", "Surgical placement of high-grade titanium artificial root followed by custom ceramic crown attachment.", 90, 850.00, "fas fa-tooth", True),
        ("Tooth Extraction & Wisdom Teeth", dept_surgery, "Gentle, painless tooth extraction for impacted or severely damaged teeth.", "Surgical or routine tooth extraction performed under local anesthesia with post-op healing care.", 45, 120.00, "fas fa-scissors", False),
        ("Invisible Braces & Aligners", dept_ortho, "Clear 3D printed aligners to straighten teeth discreetly without metal wires.", "Custom transparent thermoplastic aligners designed using 3D intraoral scanner technology.", 45, 1200.00, "fas fa-teeth-open", True),
        ("Pediatric Dental Checkup", dept_peds, "Friendly oral checkup, cavity protection, and fluoride varnish for kids.", "Child-friendly dental exam, fun oral hygiene education, cavity screening, and protective sealants.", 30, 65.00, "fas fa-smile-beam", False),
        ("Porcelain Dental Crown", dept_cosmetic, "Custom-fit tooth-colored ceramic cap to restore broken or weakened teeth.", "Precision computer-milled zirconia or porcelain crown that replicates natural tooth shape and strength.", 60, 450.00, "fas fa-crown", False),
        ("Complete & Partial Dentures", dept_surgery, "High-comfort removable full or partial acrylic dentures.", "Custom fitted full or partial dentures engineered for comfortable chewing, speaking, and natural look.", 60, 600.00, "fas fa-grip-lines", False),
        ("Gum Disease Treatment", dept_endo, "Deep root planing and laser periodontitis therapy.", "Scaling and root planing to treat bleeding gums, periodontitis pockets, and gum inflammation.", 45, 200.00, "fas fa-spa", False),
        ("Comprehensive Oral Exam & X-Ray", dept_ortho, "Full dental wellness checkup including HD digital panorama X-Ray.", "Detailed examination of teeth, gums, jaw joint, and intraoral soft tissue paired with low-radiation X-Rays.", 30, 50.00, "fas fa-notes-medical", True),
        ("Cosmetic Porcelain Veneers", dept_cosmetic, "Ultra-thin porcelain shells to correct tooth gaps, chips, and discoloration.", "Hand-crafted ceramic veneers bonded to the front surface of teeth for a flawless Hollywood smile.", 60, 550.00, "fas fa-magic", True),
    ]

    for name, dept, s_desc, d_desc, dur, price, icon, pop in services_data:
        DentalService.objects.get_or_create(
            name=name,
            defaults={
                'department': dept,
                'short_description': s_desc,
                'detailed_description': d_desc,
                'duration_minutes': dur,
                'price': price,
                'icon_class': icon,
                'is_popular': pop
            }
        )

    # 3. Create Demo Users & Profiles
    # Admin
    admin_user, created = User.objects.get_or_create(
        username='admin',
        defaults={'email': 'admin@smiledental.com', 'first_name': 'System', 'last_name': 'Admin', 'role': User.Role.ADMIN, 'is_staff': True, 'is_superuser': True}
    )
    if created:
        admin_user.set_password('AdminPass123!')
        admin_user.save()

    # Dentists
    dentists_seed = [
        ('dr.smith', 'dr.smith@smiledental.com', 'Alexander', 'Smith', dept_ortho, 'BDS, MDS (Orthodontics)', 12, 60.00, 4.9, 'Monday,Tuesday,Wednesday,Thursday,Friday', '09:00:00', '17:00:00'),
        ('dr.sarah', 'dr.sarah@smiledental.com', 'Sarah', 'Jenkins', dept_endo, 'BDS, MDS (Endodontics)', 10, 70.00, 4.9, 'Monday,Tuesday,Wednesday,Thursday,Saturday', '09:00:00', '16:30:00'),
        ('dr.michael', 'dr.michael@smiledental.com', 'Michael', 'Chang', dept_cosmetic, 'BDS, Fellowship Cosmetic Dentistry', 8, 75.00, 4.8, 'Tuesday,Wednesday,Thursday,Friday,Saturday', '10:00:00', '18:00:00'),
        ('dr.emily', 'dr.emily@smiledental.com', 'Emily', 'Watson', dept_peds, 'BDS, Diploma Pediatric Care', 7, 55.00, 4.9, 'Monday,Wednesday,Friday,Saturday', '08:30:00', '15:30:00'),
    ]

    for uname, email, fname, lname, dept, qual, exp, fee, rating, days, stime, etime in dentists_seed:
        duser, dcreated = User.objects.get_or_create(
            username=uname,
            defaults={'email': email, 'first_name': fname, 'last_name': lname, 'role': User.Role.DENTIST, 'gender': 'Male' if uname in ['dr.smith', 'dr.michael'] else 'Female'}
        )
        if dcreated:
            duser.set_password('DentistPass123!')
            duser.save()
            DentistProfile.objects.create(
                user=duser,
                department=dept,
                qualification=qual,
                experience_years=exp,
                consultation_fee=fee,
                rating=rating,
                available_days=days,
                start_time=stime,
                end_time=etime
            )

    # Patients
    patient_user, pcreated = User.objects.get_or_create(
        username='patient',
        defaults={'email': 'patient@smiledental.com', 'first_name': 'John', 'last_name': 'Doe', 'role': User.Role.PATIENT, 'phone': '+1 555-0192', 'gender': 'Male'}
    )
    if pcreated:
        patient_user.set_password('PatientPass123!')
        patient_user.save()
        PatientProfile.objects.create(user=patient_user, blood_group='O+', emergency_contact='+1 555-9988')

    patient2, p2created = User.objects.get_or_create(
        username='jane_patient',
        defaults={'email': 'jane@smiledental.com', 'first_name': 'Jane', 'last_name': 'Smith', 'role': User.Role.PATIENT, 'phone': '+1 555-0344', 'gender': 'Female'}
    )
    if p2created:
        patient2.set_password('PatientPass123!')
        patient2.save()
        PatientProfile.objects.create(user=patient2, blood_group='A+', emergency_contact='+1 555-7766')

    # 4. Create Sample Appointments & Payments
    svc_cleaning = DentalService.objects.get(name="Teeth Cleaning & Scaling")
    svc_whitening = DentalService.objects.get(name="Laser Teeth Whitening")
    dr_sarah = User.objects.get(username='dr.sarah')
    dr_smith = User.objects.get(username='dr.smith')

    today = datetime.date.today()
    tomorrow = today + datetime.timedelta(days=1)
    yesterday = today - datetime.timedelta(days=2)

    appt1, a1created = Appointment.objects.get_or_create(
        id=101,
        defaults={
            'patient': patient_user,
            'dentist': dr_sarah,
            'service': svc_cleaning,
            'appointment_date': tomorrow,
            'appointment_time': datetime.time(10, 0),
            'problem_description': 'Mild tooth sensitivity on lower molars and routine cleaning.',
            'status': Appointment.Status.CONFIRMED
        }
    )
    if a1created:
        Payment.objects.create(
            appointment=appt1,
            amount=svc_cleaning.price,
            payment_method=Payment.Method.CARD,
            status=Payment.Status.COMPLETED
        )

    appt2, a2created = Appointment.objects.get_or_create(
        id=102,
        defaults={
            'patient': patient_user,
            'dentist': dr_smith,
            'service': svc_whitening,
            'appointment_date': yesterday,
            'appointment_time': datetime.time(14, 30),
            'problem_description': 'Pre-wedding teeth whitening consultation.',
            'status': Appointment.Status.COMPLETED
        }
    )
    if a2created:
        pay2 = Payment.objects.create(
            appointment=appt2,
            amount=svc_whitening.price,
            payment_method=Payment.Method.UPI,
            status=Payment.Status.COMPLETED
        )
        Prescription.objects.create(
            appointment=appt2,
            diagnosis="Superficial enamel coffee stains. Mild gingival sensitivity.",
            medicines="Desensitizing Toothpaste - Apply twice daily\nChlorhexidine Mouthwash 0.12% - Rinse after meals for 7 days",
            advice="Avoid colored carbonated drinks and tea for 48 hours following whitening procedure.",
            follow_up_date=today + datetime.timedelta(days=14)
        )

    # 5. Create Reviews
    Review.objects.get_or_create(
        patient=patient_user,
        dentist=dr_sarah,
        defaults={'rating': 5, 'comment': 'Dr. Sarah is extremely gentle and explained every step of the cleaning procedure! Best dental visit I have ever had.'}
    )
    Review.objects.get_or_create(
        patient=patient2,
        dentist=dr_smith,
        defaults={'rating': 5, 'comment': 'State of the art clinic with no waiting times. Dr. Smith fitted my clear aligners perfectly.'}
    )

    # 6. Create FAQs
    faqs = [
        ("Are dental procedures at SmileDental painful?", "Not at all. We utilize local anesthetics, gentle technique, and modern laser equipment to ensure 100% painless and comfortable procedures."),
        ("How do I cancel or reschedule my appointment?", "You can log into your Patient Dashboard at any time up to 2 hours prior to your visit to reschedule or cancel your appointment free of charge."),
        ("Do you accept insurance or online payments?", "Yes, we accept all major Credit/Debit Cards, UPI, Net Banking, and cash. We also provide official itemized invoices for insurance claim submission."),
        ("What safety measures are in place?", "We adhere to international sterilization standards. All dental instruments undergo high-pressure autoclave sterilization, and clinical rooms are disinfected after every patient."),
    ]
    for q, a in faqs:
        FAQ.objects.get_or_create(question=q, defaults={'answer': a, 'category': 'General'})

    # 7. Create Blog Posts
    BlogPost.objects.get_or_create(
        title="5 Essential Tips for Maintaining a Whiter Smile",
        defaults={
            'author': admin_user,
            'summary': 'Simple daily habits to prevent tooth discoloration and keep your enamel bright.',
            'content': 'Tooth enamel is porous and easily susceptible to coffee, tea, and red wine stains. Daily brushing with fluoride toothpaste, flossing, and drinking water after dark beverages can significantly preserve your natural white smile.',
            'tags': 'Oral Hygiene, Whitening'
        }
    )
    BlogPost.objects.get_or_create(
        title="Why You Shouldn't Ignore Tooth Sensitivity",
        defaults={
            'author': admin_user,
            'summary': 'Sharp pain when drinking cold liquids could signal early cavity formation or thin enamel.',
            'content': 'Tooth sensitivity occurs when dentin beneath enamel is exposed due to receding gums or enamel wear. Seeking early dental intervention prevents tooth decay from reaching the nerve pulp.',
            'tags': 'Dental Care, Preventative'
        }
    )

    print("Seeding completed successfully!")

if __name__ == '__main__':
    run_seed()
