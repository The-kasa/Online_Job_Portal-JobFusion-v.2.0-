from django.core.exceptions import ValidationError
from django.utils import timezone


def validate_future_datetime(value):
    """Interview scheduled_at must be in the future (mirrors jobs.validators.validate_future_date)."""
    if value < timezone.now():
        raise ValidationError("The interview must be scheduled in the future.")
