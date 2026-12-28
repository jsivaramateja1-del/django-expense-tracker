from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import AuthenticationForm, UserCreationForm

User = get_user_model()


class SignupForm(UserCreationForm):
    """Signup for the custom User model (Day 16 Level 2)."""
    email = forms.EmailField(required=False)
    phone = forms.CharField(max_length=15, required=False)

    class Meta:
        model = User
        fields = ("username", "email", "phone")


class RememberLoginForm(AuthenticationForm):
    """Login form with a 'Remember me' checkbox (Day 16 Level 3)."""
    remember = forms.BooleanField(required=False, label="Remember me")
