from django import forms
from django.contrib.auth.forms import AuthenticationForm
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError

from accounts.models import User
from students.models import StudentProfile

from .pathways import PATHWAY_CHOICES, STUDY_STAGE_CHOICES, WORK_STYLE_CHOICES


class SiteAuthenticationForm(AuthenticationForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["username"].label = "Email"
        self.fields["username"].widget.attrs["autocomplete"] = "email"


class RegistrationForm(forms.ModelForm):
    password1 = forms.CharField(
        label="Password",
        strip=False,
        widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}),
    )
    password2 = forms.CharField(
        label="Confirm password",
        strip=False,
        widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}),
    )

    class Meta:
        model = User
        fields = ("first_name", "last_name", "email")
        widgets = {
            "first_name": forms.TextInput(attrs={"autocomplete": "given-name"}),
            "last_name": forms.TextInput(attrs={"autocomplete": "family-name"}),
            "email": forms.EmailInput(attrs={"autocomplete": "email"}),
        }

    def clean_email(self):
        email = User.objects.normalize_email(self.cleaned_data["email"])
        if User.objects.filter(email__iexact=email).exists():
            raise ValidationError("An account with this email already exists.")
        return email

    def clean(self):
        cleaned_data = super().clean()
        password1 = cleaned_data.get("password1")
        password2 = cleaned_data.get("password2")
        if password1 and password2 and password1 != password2:
            self.add_error("password2", "The passwords do not match.")
        if password1:
            validate_password(password1, User(email=cleaned_data.get("email", "")))
        return cleaned_data

    def save(self, commit=True):
        user = super().save(commit=False)
        user.email = self.cleaned_data["email"]
        user.set_password(self.cleaned_data["password1"])
        if commit:
            user.save()
        return user


class UserProfileForm(forms.ModelForm):
    class Meta:
        model = User
        fields = ("first_name", "last_name")


class StudentProfileForm(forms.ModelForm):
    class Meta:
        model = StudentProfile
        fields = ("date_of_birth", "phone_number", "district", "state", "stream")
        widgets = {
            "date_of_birth": forms.DateInput(attrs={"type": "date"}),
            "phone_number": forms.TelInput(),
        }


class PathwayAssessmentForm(forms.Form):
    area = forms.ChoiceField(
        label="Which area interests you most?",
        choices=(("", "Choose an area"), *PATHWAY_CHOICES),
    )
    stage = forms.ChoiceField(
        label="Where are you in your studies?",
        choices=(("", "Choose your current stage"), *STUDY_STAGE_CHOICES),
    )
    work_style = forms.ChoiceField(
        label="What kind of work sounds most interesting?",
        choices=(("", "Choose a work style"), *WORK_STYLE_CHOICES),
    )
