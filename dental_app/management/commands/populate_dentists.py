import os
import django

# Ensure Django settings are configured when this script is run directly (optional)
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'dental_project.settings')
django.setup()

from django.core.management.base import BaseCommand
from dental_app.models import User, Department, DentistProfile

class Command(BaseCommand):
    help = 'Delete existing dentist accounts and create a predefined set of dentists.'

    def handle(self, *args, **options):
        # Delete existing dentist users (will cascade delete profiles)
        dentist_users = User.objects.filter(role=User.Role.DENTIST)
        count_deleted = dentist_users.count()
        dentist_users.delete()
        self.stdout.write(self.style.SUCCESS(f'Deleted {count_deleted} existing dentist accounts.'))

        dentists = [
            {
                "username": "dr.smitesh",
                "full_name": "Smitesh Patel",
                "area": "Sector 22",
                "city": "Gandhinagar",
                "specialization": "General Dentist",
                "experience": 8,
                "fee": 400,
                "rating": 4.8,
            },
            {
                "username": "dr.ronak",
                "full_name": "Ronak Modi",
                "area": "Sector 7",
                "city": "Gandhinagar",
                "specialization": "Orthodontist",
                "experience": 10,
                "fee": 500,
                "rating": 4.9,
            },
            {
                "username": "dr.pranav",
                "full_name": "Pranav Solanki",
                "area": "Kudasan",
                "city": "Gandhinagar",
                "specialization": "Pediatric Dentist",
                "experience": 6,
                "fee": 350,
                "rating": 4.7,
            },
            {
                "username": "dr.vijay",
                "full_name": "Vijay Patel",
                "area": "Kudasan",
                "city": "Gandhinagar",
                "specialization": "Cosmetic Dentist",
                "experience": 12,
                "fee": 700,
                "rating": 4.9,
            },
            {
                "username": "dr.patadiya",
                "full_name": "M M Patadiya",
                "area": "Sector 21",
                "city": "Gandhinagar",
                "specialization": "Oral Surgeon",
                "experience": 15,
                "fee": 800,
                "rating": 5.0,
            },
            {
                "username": "dr.ruchit",
                "full_name": "Ruchit Thakar",
                "area": "Kudasan",
                "city": "Gandhinagar",
                "specialization": "Endodontist",
                "experience": 7,
                "fee": 450,
                "rating": 4.8,
            },
            {
                "username": "dr.bindi",
                "full_name": "Bindi Pandya",
                "area": "Gandhinagar",
                "city": "Gandhinagar",
                "specialization": "Prosthodontist",
                "experience": 9,
                "fee": 550,
                "rating": 4.8,
            },
            {
                "username": "dr.mihir",
                "full_name": "Mihir Pandya",
                "area": "Gandhinagar",
                "city": "Gandhinagar",
                "specialization": "Implantologist",
                "experience": 11,
                "fee": 900,
                "rating": 4.9,
            },
            {
                "username": "dr.jayvir",
                "full_name": "Jayvir Barad",
                "area": "Sector 24",
                "city": "Gandhinagar",
                "specialization": "Orthodontist",
                "experience": 5,
                "fee": 300,
                "rating": 4.6,
            },
            {
                "username": "dr.aumkar",
                "full_name": "Aumkar Trivedi",
                "area": "Kudasan",
                "city": "Gandhinagar",
                "specialization": "General Dentist",
                "experience": 4,
                "fee": 250,
                "rating": 4.5,
            },
            {
                "username": "dr.hetal",
                "full_name": "Hetal Shah",
                "area": "Raysan",
                "city": "Gandhinagar",
                "specialization": "Pediatric Dentist",
                "experience": 8,
                "fee": 400,
                "rating": 4.7,
            },
            {
                "username": "dr.nisarg",
                "full_name": "Nisarg Patel",
                "area": "Sargasan",
                "city": "Gandhinagar",
                "specialization": "Cosmetic Dentist",
                "experience": 10,
                "fee": 650,
                "rating": 4.8,
            },
            {
                "username": "dr.ankit",
                "full_name": "Ankit Joshi",
                "area": "Infocity",
                "city": "Gandhinagar",
                "specialization": "Oral Surgeon",
                "experience": 14,
                "fee": 850,
                "rating": 4.9,
            },
            {
                "username": "dr.dhruv",
                "full_name": "Dhruv Mehta",
                "area": "Randesan",
                "city": "Gandhinagar",
                "specialization": "Implantologist",
                "experience": 13,
                "fee": 950,
                "rating": 5.0,
            },
            {
                "username": "dr.krunal",
                "full_name": "Krunal Patel",
                "area": "Sargasan",
                "city": "Gandhinagar",
                "specialization": "Endodontist",
                "experience": 9,
                "fee": 500,
                "rating": 4.8,
            },
        ]

        for data in dentists:
            first_name, last_name = data["full_name"].split(" ", 1)
            user = User.objects.create_user(
                username=data["username"],
                password="dentist123",
                first_name=first_name,
                last_name=last_name,
                role=User.Role.DENTIST,
            )
            user.address = f"{data['area']}, {data['city']}"
            user.save()
            department, _ = Department.objects.get_or_create(name=data["specialization"])
            DentistProfile.objects.create(
                user=user,
                department=department,
                experience_years=data["experience"],
                consultation_fee=data["fee"],
                rating=data["rating"],
            )
            self.stdout.write(self.style.SUCCESS(f"Created dentist {data['username']}"))

        self.stdout.write(self.style.SUCCESS('All dentists have been created successfully.'))
