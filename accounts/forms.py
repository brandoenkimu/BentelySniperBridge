from django import forms
from django.contrib.auth.forms import UserCreationForm

from .models import User


def style_fields(form):
    """Give every field the CSS class and placeholder the auth design relies on."""
    for field in form.fields.values():
        field.widget.attrs.update(
            {"class": "auth-input", "placeholder": field.label or ""}
        )
    return form


class RegisterForm(UserCreationForm):
    email = forms.EmailField(required=True)
    accepted_terms = forms.BooleanField(
        required=True,
        label="I agree to the Terms and Conditions and the Risk Disclosure",
        error_messages={"required": "You must accept the terms to create an account."},
    )

    class Meta(UserCreationForm.Meta):
        model = User
        fields = ("username", "email")

    def save(self, commit=True):
        user = super().save(commit=False)
        user.email = self.cleaned_data["email"]
        user.role = User.Role.STARTER
        user.accepted_terms = True
        if commit:
            user.save()
        return user
