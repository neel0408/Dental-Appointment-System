import os
from typing import List
from django.db.models import QuerySet, Case, When, Value, IntegerField

# Area adjacency mapping (hard‑coded as per requirements)
AREA_ADJACENCY = {
    "Kudasan": ["Sargasan", "Raysan", "Infocity"],
    "Sargasan": ["Kudasan", "Raysan", "Randesan"],
    "Raysan": ["Kudasan", "Sargasan", "Sector 22"],
    "Randesan": ["Sargasan", "Infocity"],
    "Infocity": ["Kudasan", "Randesan", "Sector 24"],
    "Sector 21": ["Sector 22", "Sector 24"],
    "Sector 22": ["Sector 21", "Raysan", "Sector 24"],
    "Sector 24": ["Sector 21", "Sector 22", "Infocity"],
    "Sector 7": ["Sector 21", "Sector 22"],
    "Gandhinagar": ["Kudasan", "Sargasan", "Raysan", "Randesan", "Infocity", "Sector 21", "Sector 22", "Sector 24", "Sector 7"],
}

def get_adjacent_areas(area: str) -> List[str]:
    """Return a list of adjacent areas for the given area.

    If the area is not in the mapping, an empty list is returned.
    """
    return AREA_ADJACENCY.get(area, [])

def rank_doctors(doctors: QuerySet, patient_area: str) -> QuerySet:
    """Rank doctors based on proximity to *patient_area*.

    Doctors are grouped into three priority levels:
    1. Same area (priority 1)
    2. Adjacent areas (priority 2)
    3. All others (priority 3)

    Within each priority group they are ordered by descending rating,
    then ascending consultation fee, then descending experience years.
    """
    adjacent = get_adjacent_areas(patient_area)
    doctors = doctors.annotate(
        priority=Case(
            When(area=patient_area, then=Value(1)),
            When(area__in=adjacent, then=Value(2)),
            default=Value(3),
            output_field=IntegerField(),
        )
    ).order_by('priority', '-rating', 'consultation_fee', '-experience_years')
    return doctors
