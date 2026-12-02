from django import forms
from django.contrib.auth.forms import AuthenticationForm, SetPasswordForm, UserCreationForm
from .models import User


class StyledFormMixin:
    """Apply consistent CSS classes across form widgets."""

    def _apply_widget_classes(self):
        for field_name, field in self.fields.items():
            widget = field.widget
            if isinstance(widget, forms.CheckboxInput):
                widget.attrs.setdefault('class', 'kc-checkbox')
            elif isinstance(widget, forms.RadioSelect):
                widget.attrs.setdefault('class', 'kc-radio-group')
            elif isinstance(widget, forms.Select):
                widget.attrs.setdefault('class', 'kc-input kc-select')
            elif isinstance(widget, forms.Textarea):
                widget.attrs.setdefault('class', 'kc-input kc-textarea')
            else:
                widget.attrs.setdefault('class', 'kc-input')


class RegistrationForm(StyledFormMixin, UserCreationForm):
    PUBLIC_ROLE_CHOICES = [
        (User.Role.BUYER, 'Buyer — Browse, inquire & order farm produce'),
        (User.Role.FARMER, 'Farmer (Seller) — List & sell produce directly'),
        (User.Role.ADMIN, 'Admin — Manage users, listings, categories & analytics'),
    ]

    role = forms.ChoiceField(
        choices=PUBLIC_ROLE_CHOICES,
        initial=User.Role.BUYER,
        widget=forms.RadioSelect,
    )
    first_name = forms.CharField(max_length=80, required=True)
    last_name = forms.CharField(max_length=80, required=False)
    email = forms.EmailField(required=True)
    phone = forms.CharField(max_length=20, required=True)
    location = forms.CharField(max_length=120, required=True, label='City / District')
    state = forms.CharField(max_length=80, required=True)
    organization_name = forms.CharField(
        max_length=140,
        required=False,
        label='Farm / Business Name',
    )

    class Meta:
        model = User
        fields = [
            'role',
            'first_name',
            'last_name',
            'username',
            'email',
            'phone',
            'location',
            'state',
            'organization_name',
            'password1',
            'password2',
        ]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._apply_widget_classes()
        self.fields['username'].help_text = 'Letters, digits and @/./+/-/_ only.'
        self.fields['first_name'].widget.attrs['placeholder'] = 'e.g. Rajesh'
        self.fields['last_name'].widget.attrs['placeholder'] = 'e.g. Kumar'
        self.fields['username'].widget.attrs['placeholder'] = 'e.g. rajesh_farms'
        self.fields['email'].widget.attrs['placeholder'] = 'name@example.com'
        self.fields['phone'].widget.attrs['placeholder'] = '+91 98765 43210'
        self.fields['location'].widget.attrs['placeholder'] = 'e.g. Nashik'
        self.fields['state'].widget.attrs['placeholder'] = 'e.g. Maharashtra'
        self.fields['organization_name'].widget.attrs['placeholder'] = 'Green Valley Farm / FreshMart Traders'

    def clean_email(self):
        email = self.cleaned_data['email'].strip().lower()
        if User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError('An account with this email already exists.')
        return email

    def clean_role(self):
        role = self.cleaned_data.get('role')
        if role not in (User.Role.FARMER, User.Role.BUYER, User.Role.ADMIN):
            raise forms.ValidationError('Please choose Buyer, Farmer (Seller), or Admin.')
        return role


class LoginForm(StyledFormMixin, AuthenticationForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._apply_widget_classes()
        self.fields['username'].widget.attrs['placeholder'] = 'Enter your username'
        self.fields['password'].widget.attrs['placeholder'] = 'Enter your password'


class ProfileUpdateForm(StyledFormMixin, forms.ModelForm):
    class Meta:
        model = User
        fields = [
            'first_name',
            'last_name',
            'email',
            'phone',
            'location',
            'state',
            'organization_name',
            'bio',
        ]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._apply_widget_classes()


class DemoPasswordResetRequestForm(StyledFormMixin, forms.Form):
    identifier = forms.CharField(
        max_length=150,
        label='Registered Email or Username',
        widget=forms.TextInput(attrs={'placeholder': 'Enter your email or username'}),
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._apply_widget_classes()


class CustomSetPasswordForm(StyledFormMixin, SetPasswordForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._apply_widget_classes()
