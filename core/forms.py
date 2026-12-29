from accounts import phones
import re

from django import forms

from accounts.models import User
from trading.models import BrokerAccount


def _style(form, skip=()):
    for name, field in form.fields.items():
        if name in skip:
            continue
        css = "form-select dark" if isinstance(field.widget, forms.Select) else "form-control dark"
        field.widget.attrs.update({"class": css})
    return form


class ContactForm(forms.Form):
    name = forms.CharField(max_length=120)
    email = forms.EmailField()
    subject = forms.CharField(max_length=200)
    message = forms.CharField(max_length=4000, widget=forms.Textarea(attrs={"rows": 5}))
    website = forms.CharField(required=False, label="", widget=forms.TextInput(attrs={"tabindex": "-1", "autocomplete": "off"}))  # honeypot

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        _style(self, skip=("website",))


COUNTRIES = [("", "Select"), ("KE", "Kenya"), ("UG", "Uganda"), ("TZ", "Tanzania"), ("RW", "Rwanda"), ("NG", "Nigeria"),
             ("GH", "Ghana"), ("ZA", "South Africa"), ("GB", "United Kingdom"), ("US", "United States"), ("OT", "Other")]
TIMEZONES = [(z, z) for z in ("Africa/Nairobi", "Africa/Kampala", "Africa/Dar_es_Salaam", "Africa/Lagos", "Africa/Johannesburg",
                              "Europe/London", "Europe/Paris", "America/New_York", "Asia/Dubai", "Asia/Kolkata", "UTC")]


class ProfileForm(forms.ModelForm):
    country = forms.ChoiceField(choices=COUNTRIES, required=False)
    timezone = forms.ChoiceField(choices=TIMEZONES)
    phone = forms.CharField(required=False, label="Phone number", help_text="Used to send the payment prompt. For example +254712345678.")

    class Meta:
        model = User
        fields = ("first_name", "last_name", "email", "phone", "country", "timezone", "notify_signals", "notify_trades")
        labels = {"notify_signals": "Send me signal alerts on Telegram", "notify_trades": "Send me demo order alerts on Telegram"}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["email"].required = True
        for name in ("notify_signals", "notify_trades"):
            self.fields[name].widget.attrs["class"] = "form-check-input"
        _style(self)
        for name in ("notify_signals", "notify_trades"):
            self.fields[name].widget.attrs["class"] = "form-check-input"

    def clean_phone(self):
        value = self.cleaned_data["phone"].strip()
        if not value:
            return ""
        try:
            return phones.normalize(value if value.startswith(("+", "0")) else "+" + value,
                                    self.data.get("country") or "KE")
        except ValueError as exc:
            raise forms.ValidationError(str(exc))

    def clean_email(self):
        email = self.cleaned_data["email"].strip().lower()
        if User.objects.filter(email__iexact=email).exclude(pk=self.instance.pk).exists():
            raise forms.ValidationError("Another account already uses this email.")
        return email


class BrokerAccountForm(forms.ModelForm):
    class Meta:
        model = BrokerAccount
        fields = ("label", "kind", "broker", "server", "login", "currency")
        labels = {"label": "Nickname", "kind": "Account type", "login": "MT5 account number", "server": "MT5 server"}
        help_texts = {
            "login": "The number shown in MetaTrader 5. Never enter a password here.",
            "server": "For example MetaQuotes-Demo.",
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        _style(self)
        self.fields["label"].widget.attrs["placeholder"] = "Main demo"
        self.fields["broker"].widget.attrs["placeholder"] = "MetaQuotes"
        self.fields["server"].widget.attrs["placeholder"] = "MetaQuotes-Demo"
        self.fields["login"].widget.attrs["placeholder"] = "117327951"
        self.fields["kind"].required = False

    def clean_kind(self):
        return self.cleaned_data.get("kind") or BrokerAccount.Kind.DEMO

    def clean_login(self):
        value = self.cleaned_data["login"].strip()
        if not re.fullmatch(r"\d{4,12}", value):
            raise forms.ValidationError("Enter the numeric MT5 account number (4 to 12 digits). Never enter a password.")
        return value

    def clean_currency(self):
        return self.cleaned_data["currency"].strip().upper()
