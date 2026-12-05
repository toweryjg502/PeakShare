from functools import wraps

from django.contrib import messages
from django.contrib.auth.views import redirect_to_login
from django.shortcuts import redirect


def verified_required(view_func):
    """Only let logged-in users with an eligible App State address through.

    - Anonymous users are sent to the login page (and returned here afterward).
    - Logged-in users without an eligible App State address are sent to their profile.
    """
    @wraps(view_func)
    def wrapper(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return redirect_to_login(request.get_full_path())
        if not request.user.is_verified:
            messages.error(
                request,
                "Use an @appstate.edu email address to access this feature.",
            )
            return redirect('profile')
        return view_func(request, *args, **kwargs)
    return wrapper
