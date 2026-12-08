from django.contrib import messages
from django.contrib.auth import login, logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.tokens import default_token_generator
from django.core.mail import send_mail
from django.db.models import Q
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils.encoding import force_bytes, force_str
from django.utils.http import urlsafe_base64_decode, urlsafe_base64_encode

from marketplace.models import ActivityLog
from .forms import (
    CustomSetPasswordForm,
    DemoPasswordResetRequestForm,
    LoginForm,
    ProfileUpdateForm,
    RegistrationForm,
)
from .models import User


def register_view(request):
    if request.user.is_authenticated:
        return redirect('marketplace:dashboard_redirect')

    initial = {}
    role_param = request.GET.get('role')
    if role_param in (User.Role.FARMER, User.Role.BUYER):
        initial['role'] = role_param

    if request.method == 'POST':
        form = RegistrationForm(request.POST)
        if form.is_valid():
            user = form.save(commit=False)
            user.save()
            ActivityLog.record(
                action_type=ActivityLog.ActionType.REGISTER,
                actor=user,
                title=f'New {user.get_role_display()} registered: {user.display_name}',
                detail=f'@{user.username} • {user.location}, {user.state}',
            )
            login(request, user)
            messages.success(
                request,
                f'Welcome to KrishiConnect, {user.display_name}! Your {user.get_role_display()} account is ready.',
            )
            return redirect('marketplace:dashboard_redirect')
    else:
        form = RegistrationForm(initial=initial)

    return render(request, 'accounts/register.html', {'form': form})


def login_view(request):
    if request.user.is_authenticated:
        return redirect('marketplace:dashboard_redirect')

    if request.method == 'POST':
        form = LoginForm(request, data=request.POST)
        if form.is_valid():
            user = form.get_user()
            login(request, user)
            messages.success(request, f'Signed in as {user.display_name} ({user.get_role_display()}).')
            if user.is_platform_admin:
                return redirect('marketplace:admin_dashboard')
            next_url = request.POST.get('next') or request.GET.get('next')
            if next_url:
                return redirect(next_url)
            return redirect('marketplace:dashboard_redirect')
    else:
        form = LoginForm(request)

    return render(request, 'accounts/login.html', {'form': form})


def logout_view(request):
    if request.method == 'POST' or request.user.is_authenticated:
        logout(request)
        messages.info(request, 'You have been signed out safely.')
    return redirect('marketplace:home')


@login_required
def profile_view(request):
    if request.method == 'POST':
        form = ProfileUpdateForm(request.POST, instance=request.user)
        if form.is_valid():
            form.save()
            messages.success(request, 'Profile details updated successfully.')
            return redirect('accounts:profile')
    else:
        form = ProfileUpdateForm(instance=request.user)

    return render(request, 'accounts/profile.html', {'form': form})


def password_reset_request_view(request):
    if request.method == 'POST':
        form = DemoPasswordResetRequestForm(request.POST)
        if form.is_valid():
            identifier = form.cleaned_data['identifier'].strip()
            user = User.objects.filter(
                Q(email__iexact=identifier) | Q(username__iexact=identifier),
                is_active=True,
            ).first()
            if user:
                uid = urlsafe_base64_encode(force_bytes(user.pk))
                token = default_token_generator.make_token(user)
                reset_path = reverse(
                    'accounts:password_reset_confirm',
                    kwargs={'uidb64': uid, 'token': token},
                )
                reset_url = request.build_absolute_uri(reset_path)
                send_mail(
                    subject='KrishiConnect — Password Reset Request',
                    message=(
                        f'Hello {user.display_name},\n\n'
                        f'Use the link below to reset your KrishiConnect password:\n{reset_url}\n\n'
                        f'If you did not request this, ignore this email.'
                    ),
                    from_email=None,
                    recipient_list=[user.email or f'{user.username}@kisanconnect.local'],
                    fail_silently=True,
                )
                request.session['demo_reset_link'] = reset_path
                request.session['demo_reset_user'] = user.username
            else:
                request.session.pop('demo_reset_link', None)
                request.session.pop('demo_reset_user', None)

            return redirect('accounts:password_reset_done')
    else:
        form = DemoPasswordResetRequestForm()

    return render(request, 'accounts/password_reset.html', {'form': form})


def password_reset_done_view(request):
    demo_reset_link = request.session.get('demo_reset_link')
    demo_reset_user = request.session.get('demo_reset_user')
    return render(
        request,
        'accounts/password_reset_done.html',
        {
            'demo_reset_link': demo_reset_link,
            'demo_reset_user': demo_reset_user,
        },
    )


def password_reset_confirm_view(request, uidb64, token):
    user = None
    try:
        uid = force_str(urlsafe_base64_decode(uidb64))
        user = User.objects.get(pk=uid)
    except (TypeError, ValueError, OverflowError, User.DoesNotExist):
        user = None

    validlink = user is not None and default_token_generator.check_token(user, token)
    form = None

    if validlink:
        if request.method == 'POST':
            form = CustomSetPasswordForm(user, request.POST)
            if form.is_valid():
                form.save()
                request.session.pop('demo_reset_link', None)
                request.session.pop('demo_reset_user', None)
                messages.success(request, 'Your password has been reset. You can now sign in.')
                return redirect('accounts:password_reset_complete')
        else:
            form = CustomSetPasswordForm(user)

    return render(
        request,
        'accounts/password_reset_confirm.html',
        {
            'validlink': validlink,
            'form': form,
            'target_user': user,
        },
    )


def password_reset_complete_view(request):
    return render(request, 'accounts/password_reset_complete.html')
