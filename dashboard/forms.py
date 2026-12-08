import re
from django import forms
from django.contrib.auth.models import User
from django.contrib.auth.forms import UserCreationForm, AuthenticationForm
from django.db import transaction
from .models import UserProfile


class RegistrationForm(UserCreationForm):
    email = forms.EmailField(required=True, label="Email address")
    role = forms.ChoiceField(
        choices=[
            (UserProfile.ROLE_GUITARIST, 'Student / Guitarist — Practice logs, fretboard & goals'),
            (UserProfile.ROLE_INSTRUCTOR, 'Instructor — Monitor student progress & repertoire'),
        ],
        initial=UserProfile.ROLE_GUITARIST,
        label="Account Type",
        help_text="Choose 'Guitarist' to practice & log sessions, or 'Instructor' to curate songs & oversee students."
    )

    class Meta(UserCreationForm.Meta):
        model = User
        fields = ('username', 'email', 'role')

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        placeholders = {
            'username': 'e.g. carlosguitar',
            'email': 'you@example.com',
            'password1': 'Create password',
            'password2': 'Re-enter password',
        }
        for name, field in self.fields.items():
            field.help_text = None
            attrs = {
                'class': 'auth-input w-full rounded-xl px-3.5 py-2.5 text-base sm:text-sm text-white placeholder-zinc-500 outline-none'
            }
            if name in placeholders:
                attrs['placeholder'] = placeholders[name]
            field.widget.attrs.update(attrs)

    def clean_username(self):
        username = (self.cleaned_data.get('username') or '').strip()
        if not username:
            raise forms.ValidationError("Username is required.")
        if username.lower().startswith('guest_'):
            raise forms.ValidationError("Usernames starting with 'guest_' are reserved for temporary guest sessions.")
        return username

    def clean_email(self):
        email = (self.cleaned_data.get('email') or '').strip().lower()
        if not email:
            raise forms.ValidationError("Email address is required.")
        if User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError("An account with this email address already exists.")
        return email

    def clean_role(self):
        role = self.cleaned_data.get('role')
        if role not in (UserProfile.ROLE_GUITARIST, UserProfile.ROLE_INSTRUCTOR):
            raise forms.ValidationError("Please choose a valid account role.")
        return role

    def save(self, commit=True):
        user = super().save(commit=False)
        user.username = self.cleaned_data['username'].strip()
        user.email = self.cleaned_data['email'].strip().lower()
        if commit:
            with transaction.atomic():
                user.save()
                profile, _ = UserProfile.objects.get_or_create(user=user)
                profile.role = self.cleaned_data.get('role', UserProfile.ROLE_GUITARIST)
                profile.save()
        return user


class UserProfileUpdateForm(forms.Form):
    first_name = forms.CharField(max_length=50, required=False, label="First Name")
    last_name = forms.CharField(max_length=50, required=False, label="Last Name")
    email = forms.EmailField(required=True, label="Email Address")
    contact_number = forms.CharField(max_length=25, required=False, label="Contact Number")
    bio = forms.CharField(max_length=500, required=False, widget=forms.Textarea(attrs={'rows': 3}), label="Bio")
    skill_level = forms.ChoiceField(choices=UserProfile.SKILL_LEVELS, required=False, label="Guitar Skill Level")
    weekly_goal_minutes = forms.IntegerField(min_value=10, max_value=3000, required=False, label="Weekly Goal (minutes)")

    def __init__(self, *args, user=None, **kwargs):
        self.user = user
        profile = getattr(user, 'profile', None) if user else None
        self.is_instructor = bool(profile and profile.is_instructor)
        initial = kwargs.get('initial', {})
        if user:
            initial.update({
                'first_name': user.first_name,
                'last_name': user.last_name,
                'email': user.email,
            })
            if profile:
                initial.update({
                    'contact_number': profile.contact_number,
                    'bio': profile.bio,
                })
                if not self.is_instructor:
                    initial.update({
                        'skill_level': profile.skill_level,
                        'weekly_goal_minutes': profile.weekly_goal_minutes,
                    })
        kwargs['initial'] = initial
        super().__init__(*args, **kwargs)
        if self.is_instructor:
            self.fields.pop('skill_level', None)
            self.fields.pop('weekly_goal_minutes', None)
        for field in self.fields.values():
            field.widget.attrs.update({
                'class': 'w-full bg-white dark:bg-zinc-800 border border-gray-300 dark:border-zinc-700 rounded-lg p-2.5 text-gray-900 dark:text-zinc-100 focus:outline-none focus:ring-2 focus:ring-rose-500 text-base sm:text-sm'
            })

    def clean_first_name(self):
        return (self.cleaned_data.get('first_name') or '').strip()

    def clean_last_name(self):
        return (self.cleaned_data.get('last_name') or '').strip()

    def clean_email(self):
        email = (self.cleaned_data.get('email') or '').strip().lower()
        if not email:
            raise forms.ValidationError("Email is required.")
        existing = User.objects.filter(email__iexact=email)
        if self.user:
            existing = existing.exclude(pk=self.user.pk)
        if existing.exists():
            raise forms.ValidationError("This email address is already in use by another account.")
        return email

    def clean_contact_number(self):
        contact = (self.cleaned_data.get('contact_number') or '').strip()
        if not contact:
            return ''
        if not re.match(r'^[0-9+\-\s()]{7,25}$', contact):
            raise forms.ValidationError("Enter a valid contact number (digits, +, -, spaces, or parentheses).")
        digits_only = re.sub(r'\D', '', contact)
        if len(digits_only) < 7 or len(digits_only) > 15:
            raise forms.ValidationError("Contact number must contain between 7 and 15 digits.")
        return contact

    def clean_bio(self):
        bio = (self.cleaned_data.get('bio') or '').strip()
        if len(bio) > 500:
            raise forms.ValidationError("Bio cannot exceed 500 characters.")
        return bio

    def clean_weekly_goal_minutes(self):
        goal = self.cleaned_data.get('weekly_goal_minutes')
        if goal is not None and (goal < 10 or goal > 3000):
            raise forms.ValidationError("Weekly practice goal must be between 10 and 3000 minutes.")
        return goal

    def save(self):
        if not self.user:
            return None
        with transaction.atomic():
            self.user.first_name = self.cleaned_data.get('first_name', '').strip()
            self.user.last_name = self.cleaned_data.get('last_name', '').strip()
            self.user.email = self.cleaned_data['email'].strip().lower()
            self.user.save()

            profile, _ = UserProfile.objects.get_or_create(user=self.user)
            profile.contact_number = self.cleaned_data.get('contact_number', '').strip()
            profile.bio = self.cleaned_data.get('bio', '').strip()
            if not self.is_instructor:
                if self.cleaned_data.get('skill_level'):
                    profile.skill_level = self.cleaned_data['skill_level']
                if self.cleaned_data.get('weekly_goal_minutes') is not None:
                    profile.weekly_goal_minutes = self.cleaned_data['weekly_goal_minutes']
            profile.save()
        return self.user


class StyledAuthenticationForm(AuthenticationForm):
    login_role = forms.ChoiceField(
        choices=[
            ('', ''),
            (UserProfile.ROLE_GUITARIST, 'Student'),
            (UserProfile.ROLE_INSTRUCTOR, 'Instructor'),
        ],
        required=False,
        widget=forms.HiddenInput(attrs={'id': 'loginRoleInput'}),
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        placeholders = {
            'username': 'Enter your username',
            'password': 'Enter your password',
        }
        for name, field in self.fields.items():
            if name == 'login_role':
                continue
            attrs = {
                'class': 'auth-input w-full rounded-xl px-3.5 py-2.5 text-base sm:text-sm text-white placeholder-zinc-500 outline-none'
            }
            if name in placeholders:
                attrs['placeholder'] = placeholders[name]
            field.widget.attrs.update(attrs)

    def confirm_login_allowed(self, user):
        super().confirm_login_allowed(user)
        selected_role = self.cleaned_data.get('login_role')
        if selected_role in (UserProfile.ROLE_GUITARIST, UserProfile.ROLE_INSTRUCTOR):
            profile = getattr(user, 'profile', None)
            actual_role = profile.role if profile else UserProfile.ROLE_GUITARIST
            if actual_role != selected_role:
                if actual_role == UserProfile.ROLE_INSTRUCTOR:
                    raise forms.ValidationError(
                        "This account is registered as an Instructor. Click 'Change role' to sign in as an Instructor.",
                        code='role_mismatch',
                    )
                raise forms.ValidationError(
                    "This account is registered as a Student. Click 'Change role' to sign in as a Student.",
                    code='role_mismatch',
                )
