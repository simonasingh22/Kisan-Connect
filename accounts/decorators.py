from functools import wraps
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import render


def role_required(*allowed_roles):
    """Ensure the authenticated user holds one of the allowed roles."""

    def decorator(view_func):
        @login_required
        @wraps(view_func)
        def _wrapped(request, *args, **kwargs):
            user = request.user
            if user.is_superuser and 'admin' in allowed_roles:
                return view_func(request, *args, **kwargs)
            if user.role in allowed_roles:
                return view_func(request, *args, **kwargs)
            messages.error(
                request,
                'You do not have permission to access that section with your current role.',
            )
            return render(
                request,
                '403.html',
                {'allowed_roles': allowed_roles},
                status=403,
            )

        return _wrapped

    return decorator
