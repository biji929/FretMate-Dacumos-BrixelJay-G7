from django import forms
from django.contrib.auth.models import User
from django.contrib.auth.forms import UserCreationForm, AuthenticationForm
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

    def clean_email(self):
        email = self.cleaned_data.get('email', '').strip().lower()
        if not email:
            raise forms.ValidationError("Email address is required.")
        if User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError("An account with this email address already exists.")
        return email

    def save(self, commit=True):
        user = super().save(commit=False)
        user.email = self.cleaned_data.get('email', '').strip().lower()
        if commit:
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
        initial = kwargs.get('initial', {})
        if user:
            initial.update({
                'first_name': user.first_name,
                'last_name': user.last_name,
                'email': user.email,
            })
            profile = getattr(user, 'profile', None)
            if profile:
                initial.update({
                    'contact_number': profile.contact_number,
                    'bio': profile.bio,
                    'skill_level': profile.skill_level,
                    'weekly_goal_minutes': profile.weekly_goal_minutes,
                })
        kwargs['initial'] = initial
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            field.widget.attrs.update({
                'class': 'w-full bg-white dark:bg-gray-700 border border-gray-300 dark:border-gray-600 rounded-lg p-2.5 text-gray-900 dark:text-gray-100 focus:outline-none focus:ring-2 focus:ring-blue-500 text-sm'
            })

    def clean_email(self):
        email = self.cleaned_data.get('email', '').strip().lower()
        if not email:
            raise forms.ValidationError("Email is required.")
        # Check if email is already used by another user
        existing = User.objects.filter(email__iexact=email)
        if self.user:
            existing = existing.exclude(pk=self.user.pk)
        if existing.exists():
            raise forms.ValidationError("This email address is already in use by another account.")
        return email

    def save(self):
        if not self.user:
            return None
        self.user.first_name = self.cleaned_data.get('first_name', '').strip()
        self.user.last_name = self.cleaned_data.get('last_name', '').strip()
        self.user.email = self.cleaned_data['email'].strip().lower()
        self.user.save()

        profile, _ = UserProfile.objects.get_or_create(user=self.user)
        profile.contact_number = self.cleaned_data.get('contact_number', '').strip()
        profile.bio = self.cleaned_data.get('bio', '').strip()
        if 'skill_level' in self.cleaned_data and self.cleaned_data['skill_level']:
            profile.skill_level = self.cleaned_data['skill_level']
        if 'weekly_goal_minutes' in self.cleaned_data and self.cleaned_data['weekly_goal_minutes']:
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
