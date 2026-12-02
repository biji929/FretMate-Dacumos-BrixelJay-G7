from urllib.parse import urlparse
from django import forms
from django.db import transaction
from .models import Tab, Chord


class SongForm(forms.ModelForm):
    class Meta:
        model = Tab
        fields = ['title', 'artist', 'genre', 'difficulty', 'key', 'youtube_url', 'audio_url', 'associated_chords', 'content']
        widgets = {
            'title': forms.TextInput(attrs={
                'class': 'w-full bg-white dark:bg-gray-700 border border-gray-300 dark:border-gray-600 rounded-xl px-4 py-2.5 text-gray-900 dark:text-gray-100 placeholder-gray-400 focus:outline-none focus:ring-2 focus:ring-blue-500 text-sm transition',
                'placeholder': 'e.g. Wonderwall',
                'required': True,
                'id': 'songTitleInput'
            }),
            'artist': forms.TextInput(attrs={
                'class': 'w-full bg-white dark:bg-gray-700 border border-gray-300 dark:border-gray-600 rounded-xl px-4 py-2.5 text-gray-900 dark:text-gray-100 placeholder-gray-400 focus:outline-none focus:ring-2 focus:ring-blue-500 text-sm transition',
                'placeholder': 'e.g. Oasis',
                'required': True,
                'id': 'songArtistInput'
            }),
            'genre': forms.Select(attrs={
                'class': 'w-full bg-white dark:bg-gray-700 border border-gray-300 dark:border-gray-600 rounded-xl px-4 py-2.5 text-gray-900 dark:text-gray-100 focus:outline-none focus:ring-2 focus:ring-blue-500 text-sm cursor-pointer transition',
                'id': 'songGenreInput'
            }),
            'difficulty': forms.Select(attrs={
                'class': 'w-full bg-white dark:bg-gray-700 border border-gray-300 dark:border-gray-600 rounded-xl px-4 py-2.5 text-gray-900 dark:text-gray-100 focus:outline-none focus:ring-2 focus:ring-blue-500 text-sm cursor-pointer transition',
                'id': 'songDifficultyInput'
            }),
            'key': forms.TextInput(attrs={
                'class': 'w-full bg-white dark:bg-gray-700 border border-gray-300 dark:border-gray-600 rounded-xl px-4 py-2.5 text-gray-900 dark:text-gray-100 placeholder-gray-400 focus:outline-none focus:ring-2 focus:ring-blue-500 text-sm transition',
                'placeholder': 'e.g. G, C, or Em',
                'id': 'songKeyInput'
            }),
            'youtube_url': forms.URLInput(attrs={
                'class': 'w-full bg-white dark:bg-gray-700 border border-gray-300 dark:border-gray-600 rounded-xl px-4 py-2.5 text-gray-900 dark:text-gray-100 placeholder-gray-400 focus:outline-none focus:ring-2 focus:ring-red-500 text-sm transition',
                'placeholder': 'e.g. https://www.youtube.com/watch?v=bx1Bh8ZvH84',
                'id': 'songYoutubeInput'
            }),
            'audio_url': forms.URLInput(attrs={
                'class': 'w-full bg-white dark:bg-gray-700 border border-gray-300 dark:border-gray-600 rounded-xl px-4 py-2.5 text-gray-900 dark:text-gray-100 placeholder-gray-400 focus:outline-none focus:ring-2 focus:ring-emerald-500 text-sm transition',
                'placeholder': 'e.g. https://example.com/audio/track.mp3',
                'id': 'songAudioInput'
            }),
            'associated_chords': forms.SelectMultiple(attrs={
                'class': 'w-full bg-white dark:bg-gray-700 border border-gray-300 dark:border-gray-600 rounded-xl p-3 text-gray-900 dark:text-gray-100 focus:outline-none focus:ring-2 focus:ring-blue-500 text-sm h-36 transition',
                'id': 'songChordsInput'
            }),
            'content': forms.Textarea(attrs={
                'rows': 10,
                'class': 'w-full bg-stone-900 text-stone-100 border border-stone-700 rounded-xl p-4 font-mono text-xs placeholder-stone-500 focus:outline-none focus:ring-2 focus:ring-blue-500 leading-relaxed transition',
                'placeholder': "Capo: 2nd Fret | Strumming: D-D-D-D-DU\n\n[Verse 1]\nEm7          G\nToday is gonna be the day...\n\n[Chorus]\nCadd9        Em7\nBecause maybe...",
                'required': True,
                'id': 'songContentInput'
            }),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['associated_chords'].queryset = Chord.objects.all().order_by('name')
        self.fields['associated_chords'].required = False
        self.fields['key'].required = False
        self.fields['youtube_url'].required = False
        self.fields['audio_url'].required = False

    def clean_title(self):
        title = (self.cleaned_data.get('title') or '').strip()
        if not title:
            raise forms.ValidationError("Song title is required.")
        return title

    def clean_artist(self):
        artist = (self.cleaned_data.get('artist') or '').strip()
        if not artist:
            raise forms.ValidationError("Artist name is required.")
        return artist

    def clean_content(self):
        content = (self.cleaned_data.get('content') or '').strip()
        if not content:
            raise forms.ValidationError("Song tablature or chord sheet content is required.")
        if len(content) > 20000:
            raise forms.ValidationError("Tab content cannot exceed 20,000 characters.")
        return content

    def clean_youtube_url(self):
        url = (self.cleaned_data.get('youtube_url') or '').strip()
        if not url:
            return ''
        parsed = urlparse(url)
        host = (parsed.hostname or '').lower()
        allowed_hosts = {'youtube.com', 'www.youtube.com', 'm.youtube.com', 'youtu.be', 'www.youtube-nocookie.com'}
        if parsed.scheme not in ('http', 'https') or host not in allowed_hosts:
            raise forms.ValidationError("Please enter a valid YouTube link (youtube.com or youtu.be).")
        return url

    def clean(self):
        cleaned_data = super().clean()
        title = cleaned_data.get('title')
        artist = cleaned_data.get('artist')
        if title and artist:
            dup_qs = Tab.objects.filter(title__iexact=title, artist__iexact=artist)
            if self.instance.pk:
                dup_qs = dup_qs.exclude(pk=self.instance.pk)
            if dup_qs.exists():
                raise forms.ValidationError(f'"{title}" by {artist} already exists in the Song Library.')
        return cleaned_data

    def save(self, commit=True):
        if not commit:
            return super().save(commit=False)
        with transaction.atomic():
            return super().save(commit=True)
