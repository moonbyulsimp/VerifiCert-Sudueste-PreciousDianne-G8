from django.utils import timezone
from django.conf import settings
from django.db import models
from django.core.validators import RegexValidator

name_validator = RegexValidator(
    r"^[^\d_!@#$%^&*()+=\[\]{}:;\"\\|<>/?~`]+$",
    "Names cannot contain digits or special symbols.")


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

    first_name = models.CharField(max_length=60, validators=[name_validator])
    last_name = models.CharField(max_length=60, validators=[name_validator])
    email = models.EmailField(unique=True)
    participant_type = models.CharField(max_length=10, choices=Type.choices, default=Type.STUDENT)
    student_id = models.CharField(max_length=30, blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='created_participants')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['last_name', 'first_name']
        constraints = [
            models.UniqueConstraint(
                fields=['student_id'], condition=~models.Q(student_id=''),
                name='unique_student_id',
                violation_error_message='This student ID is already registered.'),
        ]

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


class Certificate(models.Model):
    class ClaimStatus(models.TextChoices):
        UNCLAIMED = 'UNCLAIMED', 'Unclaimed'
        CLAIMED = 'CLAIMED', 'Claimed'

    # OneToOne = the database blocks a second certificate for the same registration
    registration = models.OneToOneField(Registration, on_delete=models.PROTECT, related_name='certificate')
    certificate_number = models.CharField(max_length=30, unique=True, editable=False)
    issued_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='issued_certificates')
    issued_at = models.DateTimeField(auto_now_add=True)
    claim_status = models.CharField(max_length=10, choices=ClaimStatus.choices, default=ClaimStatus.UNCLAIMED)
    claimed_at = models.DateTimeField(null=True, blank=True)
    remarks = models.CharField(max_length=255, blank=True)

    class Meta:
        ordering = ['-issued_at']
        constraints = [
            models.CheckConstraint(
                condition=models.Q(claim_status='UNCLAIMED') | models.Q(claimed_at__isnull=False),
                name='claimed_requires_date'),
        ]

    def save(self, *args, **kwargs):
        if self.claim_status == self.ClaimStatus.CLAIMED and not self.claimed_at:
            self.claimed_at = timezone.now()
        elif self.claim_status == self.ClaimStatus.UNCLAIMED:
            self.claimed_at = None
        if not self.certificate_number:
            r = self.registration
            self.certificate_number = f"VC-{r.event.event_date.year}-{r.event_id:03d}-{r.pk:05d}"
        super().save(*args, **kwargs)

    def __str__(self):
        return self.certificate_number