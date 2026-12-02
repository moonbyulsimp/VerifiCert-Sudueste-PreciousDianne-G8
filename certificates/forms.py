from datetime import timedelta

from django import forms
from django.utils import timezone

from accounts.models import CustomUser
from .models import Certificate, Event, Participant, Registration


class EventForm(forms.ModelForm):
    class Meta:
        model = Event
        fields = ['name', 'description', 'event_date', 'venue', 'coordinator']
        widgets = {
            'event_date': forms.DateInput(attrs={'type': 'date'}),
            'description': forms.Textarea(attrs={'rows': 3}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['coordinator'].queryset = CustomUser.objects.filter(role=CustomUser.Role.COORDINATOR)

    def clean_name(self):
        return self.cleaned_data['name'].strip()

    def clean_venue(self):
        return self.cleaned_data['venue'].strip()

    def clean_event_date(self):
        d = self.cleaned_data['event_date']
        if d.year < 2000 or d > timezone.localdate() + timedelta(days=730):
            raise forms.ValidationError(
                'Enter a realistic event date (not before 2000 and within the next 2 years).')
        return d


class ParticipantForm(forms.ModelForm):
    class Meta:
        model = Participant
        fields = ['first_name', 'last_name', 'email', 'participant_type', 'student_id']

    def clean_first_name(self):
        return self.cleaned_data['first_name'].strip()

    def clean_last_name(self):
        return self.cleaned_data['last_name'].strip()

    def clean_email(self):
        return self.cleaned_data['email'].strip().lower()

    def clean_student_id(self):
        return self.cleaned_data.get('student_id', '').strip()

    def clean(self):
        data = super().clean()
        if data.get('participant_type') == Participant.Type.STUDENT and not data.get('student_id'):
            self.add_error('student_id', 'Student ID is required for students.')
        return data


class RegistrationForm(forms.ModelForm):
    class Meta:
        model = Registration
        fields = ['participant']

    def __init__(self, *args, event=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['participant'].queryset = Participant.objects.exclude(registrations__event=event)


class CertificateForm(forms.ModelForm):
    class Meta:
        model = Certificate
        fields = ['claim_status', 'remarks']

    def clean_remarks(self):
        return self.cleaned_data['remarks'].strip()