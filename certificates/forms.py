from django import forms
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


class ParticipantForm(forms.ModelForm):
    class Meta:
        model = Participant
        fields = ['first_name', 'last_name', 'email', 'participant_type', 'student_id']

    def clean_email(self):
        return self.cleaned_data['email'].lower()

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