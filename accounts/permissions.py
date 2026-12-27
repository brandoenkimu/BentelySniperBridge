from functools import wraps

from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied

# Higher number = more access.
ROLE_RANK = {"starter": 1, "regular": 2, "vip": 3, "vvip": 4, "admin": 5}
ROLE_LABELS = {"starter": "Starter", "regular": "Regular", "vip": "VIP", "vvip": "VVIP", "admin": "Admin"}
# How many demo broker accounts each level may register.
ACCOUNT_LIMITS = {"starter": 1, "regular": 2, "vip": 5, "vvip": 10, "admin": 50}


def user_rank(user):
    """Numeric access level. Superusers always count as admin."""
    if user.is_superuser:
        return ROLE_RANK["admin"]
    return ROLE_RANK.get(getattr(user, "effective_role", getattr(user, "role", "")), 0)


def require_role(min_role):
    """Allow users whose role is at least `min_role`.

    Guests are sent to the login page. Logged-in users with a lower role get 403.
    """

    def decorator(view_func):
        @wraps(view_func)
        @login_required
        def wrapper(request, *args, **kwargs):
            if user_rank(request.user) >= ROLE_RANK[min_role]:
                return view_func(request, *args, **kwargs)
            raise PermissionDenied

        return wrapper

    return decorator
