"""
Place at: app/plan_storage.py

Saves a plan dict ({"days": [...]}) into WorkoutDay / Exercise rows in ONE transaction,
replacing whatever the member's plan contained before.
"""
from django.db import transaction

from .models import Exercise, WorkoutDay

@transaction.atomic
def save_plan_data(plan, data):
    plan.days.all().delete()

    for d in data['days']:
        day = WorkoutDay.objects.create(
            plan=plan,
            day=d['day'],
            is_rest_day=d['is_rest_day'],
            focus=d['focus'],
            est_minutes=d.get('est_minutes', 0),
            est_calories=d.get('est_calories')
        )

        Exercise.objects.bulk_create([
            Exercise(day=day, **ex)
            for ex in d['exercises']
        ])

    return plan