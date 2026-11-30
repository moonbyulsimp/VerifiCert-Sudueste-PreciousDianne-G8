from django.conf import settings
from django.db import models


class Event(models.Model):
    name = models.CharField(max_length=150)
    description = models.TextField(blank=True)
    event_date = models.DateField()
    venue = models.CharField(max_length=150)
    coordinator = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='assigned_events', limit_choices_to={'role': 'COORDINATOR'})
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='created_events')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-event_date']
        constraints = [models.UniqueConstraint(fields=['name', 'event_date'], name='unique_event_name_date')]

    def __str__(self):
        return f"{self.name} ({self.event_date})"


class Participant(models.Model):
    class Type(models.TextChoices):
        STUDENT = 'STUDENT', 'Student'
        GUEST = 'GUEST', 'Guest'

    first_name = models.CharField(max_length=60)
    last_name = models.CharField(max_length=60)
    email = models.EmailField(unique=True)
    participant_type = models.CharField(max_length=10, choices=Type.choices, default=Type.STUDENT)
    student_id = models.CharField(max_length=30, blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='created_participants')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['last_name', 'first_name']

    @property
    def full_name(self):
        return f"{self.first_name} {self.last_name}"

    def __str__(self):
        return self.full_name


class Registration(models.Model):
    event = models.ForeignKey(Event, on_delete=models.CASCADE, related_name='registrations')
    participant = models.ForeignKey(Participant, on_delete=models.CASCADE, related_name='registrations')
    attended = models.BooleanField(default=False)
    registered_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='registrations_made')
    registered_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=['event', 'participant'], name='unique_event_participant')]

    def __str__(self):
        return f"{self.participant} - {self.event.name}"