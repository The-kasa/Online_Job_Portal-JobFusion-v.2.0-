from django.core.exceptions import ValidationError
from django.utils import timezone


def validate_future_date(value):
    if value < timezone.localdate():
        raise ValidationError("The application deadline must be in the future.")
