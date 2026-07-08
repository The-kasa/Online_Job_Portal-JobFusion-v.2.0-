import hashlib

from django import template
from django.urls import NoReverseMatch, reverse

register = template.Library()


@register.filter
def initials(user):
    """
    Return up to 2 uppercase initials for a navbar avatar badge.

    "Bikash Kadayat" -> "BK" (first letter of first + last name).
    A user with no full name set falls back to the first 2 characters of
    their username, uppercased (e.g. "ram_seeker" -> "RA").
    """
    full_name = user.get_full_name().strip() if hasattr(user, "get_full_name") else ""
    if full_name:
        parts = full_name.split()
        if len(parts) >= 2:
            return (parts[0][0] + parts[-1][0]).upper()
        return parts[0][:2].upper()
    return getattr(user, "username", "")[:2].upper()


# The 6 filters/tags below are not called from any template in this project
# as of this writing (confirmed via grep across all *.html before adding
# these) — they were requested as available utilities, added without
# removing or renaming the `initials` filter above, which navbar.html
# already depends on.

@register.filter
def get_initials(value):
    """
    Return uppercase initials from a plain name/username string.

    Unlike `initials` above (which takes a User object and always returns
    2 characters, falling back to the username), this takes a plain
    string and returns one letter per word: "Bikash Kadayat" -> "BK",
    "ram_seeker" -> "R" (single word -> single letter).
    """
    if not value:
        return ""
    parts = str(value).split()
    return "".join(part[0] for part in parts).upper()


@register.filter
def format_salary(value):
    """Format a numeric salary as "Rs. 80,000"; None/blank -> "Negotiable"."""
    if value in (None, ""):
        return "Negotiable"
    try:
        return f"Rs. {int(value):,}"
    except (TypeError, ValueError):
        return "Negotiable"


@register.filter
def multiply(value, arg):
    """Multiply two numbers; non-numeric input returns 0."""
    try:
        return float(value) * float(arg)
    except (TypeError, ValueError):
        return 0


@register.filter
def truncate_words_smart(value, num=15):
    """Truncate `value` to at most `num` whole words, appending "..." if cut."""
    if not value:
        return value
    words = str(value).split()
    num = int(num)
    if len(words) <= num:
        return value
    return " ".join(words[:num]) + "..."


@register.filter
def field_type(field):
    """Return a form field's widget class name, e.g. "EmailInput", "PasswordInput"."""
    return field.field.widget.__class__.__name__


_AVATAR_COLORS = [
    "#10B981",  # emerald
    "#059669",  # emerald dark
    "#0EA5E9",  # cyan
    "#8B5CF6",  # violet
    "#EC4899",  # pink
]


@register.simple_tag
def get_avatar_color(username):
    """Return a hex color, consistent per username, from a fixed palette."""
    if not username:
        return _AVATAR_COLORS[0]
    index = int(hashlib.md5(str(username).encode()).hexdigest(), 16) % len(_AVATAR_COLORS)
    return _AVATAR_COLORS[index]


@register.simple_tag(takes_context=True)
def active_nav(context, url_name):
    """
    Return "active" if the current request resolves to `url_name`.

    Usage: <a class="nav-link {% active_nav 'jobs:list' %}">
    Gracefully returns "" if there's no request/resolver_match in context,
    or if url_name doesn't reverse to a real URL.
    """
    request = context.get("request")
    if request is None or not getattr(request, "resolver_match", None):
        return ""
    try:
        if request.path == reverse(url_name):
            return "active"
    except NoReverseMatch:
        return ""
    return ""
