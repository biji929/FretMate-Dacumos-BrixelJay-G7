from django import forms
from django.db.models import Sum
from django.utils import timezone
from .models import PracticeSession


class PracticeSessionForm(forms.ModelForm):
    class Meta:
        model = PracticeSession
        fields = ['duration_minutes', 'focus_area', 'notes']
        widgets = {
            'duration_minutes': forms.NumberInput(attrs={
                'class': 'w-full bg-white dark:bg-gray-700 border border-gray-300 dark:border-gray-600 rounded-lg px-3.5 py-2.5 text-gray-900 dark:text-gray-100 placeholder-gray-400 dark:placeholder-gray-400 focus:outline-none focus:ring-2 focus:ring-blue-500 focus:border-transparent transition text-base',
                'placeholder': 'e.g. 30',
                'min': '1',
                'max': '600',
                'id': 'id_duration_minutes',
            }),
            'focus_area': forms.Select(attrs={
                'class': 'w-full bg-white dark:bg-gray-700 border border-gray-300 dark:border-gray-600 rounded-lg px-3.5 py-2.5 text-gray-900 dark:text-gray-100 focus:outline-none focus:ring-2 focus:ring-blue-500 focus:border-transparent transition text-base cursor-pointer',
                'id': 'id_focus_area',
            }),
            'notes': forms.Textarea(attrs={
                'rows': 3,
                'maxlength': '500',
                'class': 'w-full bg-white dark:bg-gray-700 border border-gray-300 dark:border-gray-600 rounded-lg px-3.5 py-2.5 text-gray-900 dark:text-gray-100 placeholder-gray-400 dark:placeholder-gray-400 focus:outline-none focus:ring-2 focus:ring-blue-500 focus:border-transparent transition text-base',
                'placeholder': 'Optional: What did you practice? (e.g., F chord barre transition, pentatonic scale, fingerpicking)',
                'id': 'id_notes',
            }),
        }

    def __init__(self, *args, user=None, **kwargs):
        self.user = user
        super().__init__(*args, **kwargs)
        for name, field in self.fields.items():
            if 'class' in field.widget.attrs:
                continue
            field.widget.attrs['class'] = (
                'w-full bg-white dark:bg-gray-700 border border-gray-300 dark:border-gray-600 '
                'rounded-lg px-3.5 py-2.5 text-gray-900 dark:text-gray-100 placeholder-gray-400 '
                'focus:outline-none focus:ring-2 focus:ring-blue-500'
            )

    def clean_duration_minutes(self):
        duration = self.cleaned_data.get('duration_minutes')
        if duration is None:
            raise forms.ValidationError("Practice duration is required.")
        if duration < 1:
            raise forms.ValidationError("Practice duration must be at least 1 minute.")
        if duration > 600:
            raise forms.ValidationError("A single practice session cannot exceed 600 minutes (10 hours).")
        return duration

    def clean_focus_area(self):
        focus = (self.cleaned_data.get('focus_area') or '').strip()
        valid_choices = {choice[0] for choice in PracticeSession.FOCUS_AREAS}
        if focus not in valid_choices:
            raise forms.ValidationError("Please select a valid focus area (Chords, Songs, Scales, or Rhythm).")
        return focus

    def clean_notes(self):
        notes = (self.cleaned_data.get('notes') or '').strip()
        if len(notes) > 500:
            raise forms.ValidationError("Practice notes cannot exceed 500 characters.")
        return notes

    def clean(self):
        cleaned_data = super().clean()
        duration = cleaned_data.get('duration_minutes')
        target_user = getattr(self, 'user', None) or (self.instance.user if self.instance.pk else None)

        if duration is not None and target_user is not None:
            target_date = self.instance.date if (self.instance.pk and self.instance.date) else timezone.localdate()
            existing_qs = PracticeSession.objects.filter(user=target_user, date=target_date)
            if self.instance.pk:
                existing_qs = existing_qs.exclude(pk=self.instance.pk)
            existing_total = existing_qs.aggregate(total=Sum('duration_minutes'))['total'] or 0

            if existing_total + duration > PracticeSession.MAX_DAILY_MINUTES:
                remaining = max(0, PracticeSession.MAX_DAILY_MINUTES - existing_total)
                raise forms.ValidationError(
                    f"Daily practice limit exceeded: you already have {existing_total} minutes logged "
                    f"for {target_date:%b %d, %Y}. Total daily practice cannot exceed "
                    f"{PracticeSession.MAX_DAILY_MINUTES} minutes (remaining today: {remaining} min)."
                )

        return cleaned_data
