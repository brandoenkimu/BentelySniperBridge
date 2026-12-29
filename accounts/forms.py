from django import forms
from django.contrib.auth.forms import UserCreationForm

from . import phones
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
    country = forms.ChoiceField(choices=phones.country_choices, initial="KE", label="Country")
    phone = forms.CharField(max_length=20, label="Phone number")
    accepted_terms = forms.BooleanField(
        required=True,
        label="I agree to the Terms and Conditions and the Risk Disclosure",
        error_messages={"required": "You must accept the terms to create an account."},
    )

    class Meta(UserCreationForm.Meta):
        model = User
        fields = ("username", "email")

    def clean(self):
        data = super().clean()
        if data.get("phone"):
            try:
                data["phone"] = phones.normalize(data["phone"], data.get("country"))
            except ValueError as exc:
                self.add_error("phone", str(exc))
        return data

    def save(self, commit=True):
        user = super().save(commit=False)
        user.email = self.cleaned_data["email"]
        user.role = User.Role.STARTER
        user.accepted_terms = True
        user.country, user.phone = self.cleaned_data["country"], self.cleaned_data["phone"]
        if commit:
            user.save()
        return user
