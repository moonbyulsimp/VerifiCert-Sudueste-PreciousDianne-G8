from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin, UserPassesTestMixin
from django.contrib.messages.views import SuccessMessageMixin
from django.core.exceptions import PermissionDenied
from django.db.models import ProtectedError, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse, reverse_lazy
from django.views.decorators.http import require_POST
from django.views.generic import CreateView, DeleteView, DetailView, ListView, UpdateView
from django.db import IntegrityError, transaction

from accounts.decorators import role_required
from accounts.models import CustomUser
from .forms import EventForm, ParticipantForm, RegistrationForm, CertificateForm
from .models import Event, Participant, Registration, Certificate
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme

ADMIN = CustomUser.Role.ADMIN
COORDINATOR = CustomUser.Role.COORDINATOR
ADVISER = CustomUser.Role.ADVISER


# ---------- helpers ----------
def parse_int(value):
    """Turn a URL value into an int, or None if it is not a number (prevents crashes)."""
    try:
        return int(value)
    except (TypeError, ValueError):
        return None

class RoleMixin(LoginRequiredMixin, UserPassesTestMixin):
    allowed_roles = ()

    def test_func(self):
        return self.request.user.role in self.allowed_roles


class AdminOnlyMixin(RoleMixin):
    allowed_roles = (ADMIN,)


class AllRolesMixin(RoleMixin):
    allowed_roles = (ADMIN, COORDINATOR, ADVISER)


class SafeDeleteMixin:
    """Shows a message instead of crashing when a record is protected."""
    success_message = 'Deleted successfully.'

    def form_valid(self, form):
        try:
            response = super().form_valid(form)
        except ProtectedError:
            messages.error(self.request, 'Cannot delete: certificates were already issued for this record.')
            return redirect(self.success_url)
        messages.success(self.request, self.success_message)
        return response


def events_for(user):
    qs = Event.objects.select_related('coordinator')
    if user.role == COORDINATOR:
        qs = qs.filter(coordinator=user)   # coordinators only see assigned events
    return qs


# ---------- events ----------
class EventListView(AllRolesMixin, ListView):
    template_name = 'certificates/event_list.html'
    context_object_name = 'events'

    def get_queryset(self):
        qs = events_for(self.request.user)
        q = self.request.GET.get('q', '').strip()
        if q:
            qs = qs.filter(Q(name__icontains=q) | Q(venue__icontains=q))
        return qs


class EventDetailView(AllRolesMixin, DetailView):
    template_name = 'certificates/event_detail.html'
    context_object_name = 'event'

    def get_queryset(self):
        return events_for(self.request.user)   # other coordinators' events -> 404

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx['registrations'] = self.object.registrations.select_related('participant', 'certificate')
        return ctx


class EventCreateView(AdminOnlyMixin, SuccessMessageMixin, CreateView):
    model = Event
    form_class = EventForm
    template_name = 'form.html'
    success_url = reverse_lazy('event_list')
    success_message = 'Event created successfully.'
    extra_context = {'title': 'Add Event', 'back_url': reverse_lazy('event_list')}

    def form_valid(self, form):
        form.instance.created_by = self.request.user
        return super().form_valid(form)


class EventUpdateView(AdminOnlyMixin, SuccessMessageMixin, UpdateView):
    model = Event
    form_class = EventForm
    template_name = 'form.html'
    success_url = reverse_lazy('event_list')
    success_message = 'Event updated successfully.'
    extra_context = {'title': 'Edit Event', 'back_url': reverse_lazy('event_list')}


class EventDeleteView(AdminOnlyMixin, SafeDeleteMixin, DeleteView):
    model = Event
    template_name = 'confirm_delete.html'
    success_url = reverse_lazy('event_list')
    success_message = 'Event deleted.'
    extra_context = {'back_url': reverse_lazy('event_list')}


# ---------- participants ----------
class ParticipantListView(AdminOnlyMixin, ListView):
    model = Participant
    template_name = 'certificates/participant_list.html'
    context_object_name = 'participants'

    def get_queryset(self):
        qs = Participant.objects.all()
        q = self.request.GET.get('q', '').strip()
        if q:
            qs = qs.filter(Q(first_name__icontains=q) | Q(last_name__icontains=q) | Q(email__icontains=q))
        return qs


class ParticipantCreateView(AdminOnlyMixin, SuccessMessageMixin, CreateView):
    model = Participant
    form_class = ParticipantForm
    template_name = 'form.html'
    success_url = reverse_lazy('participant_list')
    success_message = 'Participant added successfully.'
    extra_context = {'title': 'Add Participant', 'back_url': reverse_lazy('participant_list')}

    def form_valid(self, form):
        form.instance.created_by = self.request.user
        return super().form_valid(form)


class ParticipantUpdateView(AdminOnlyMixin, SuccessMessageMixin, UpdateView):
    model = Participant
    form_class = ParticipantForm
    template_name = 'form.html'
    success_url = reverse_lazy('participant_list')
    success_message = 'Participant updated successfully.'
    extra_context = {'title': 'Edit Participant', 'back_url': reverse_lazy('participant_list')}


class ParticipantDeleteView(AdminOnlyMixin, SafeDeleteMixin, DeleteView):
    model = Participant
    template_name = 'confirm_delete.html'
    success_url = reverse_lazy('participant_list')
    success_message = 'Participant deleted.'
    extra_context = {'back_url': reverse_lazy('participant_list')}


# ---------- registrations and attendance ----------
@role_required(ADMIN)
def register_participant(request, event_id):
    event = get_object_or_404(Event, pk=event_id)
    form = RegistrationForm(request.POST or None, event=event)
    if request.method == 'POST':
        if form.is_valid():
            reg = form.save(commit=False)
            reg.event = event
            reg.registered_by = request.user
            try:
                with transaction.atomic():
                    reg.save()
            except IntegrityError:
                messages.error(request, 'This participant is already registered for this event.')
                return redirect('event_detail', pk=event.pk)
            messages.success(request, f"{reg.participant} registered to {event.name}.")
            return redirect('event_detail', pk=event.pk)
        messages.error(request, 'Please fix the errors below.')
    return render(request, 'form.html', {
        'form': form, 'title': f'Register Participant - {event.name}',
        'back_url': reverse('event_detail', args=[event.pk]),
    })


@role_required(ADMIN)
@require_POST
def remove_registration(request, pk):
    reg = get_object_or_404(Registration, pk=pk)
    event_id = reg.event_id
    if getattr(reg, 'certificate', None):
        messages.error(request, 'Cannot remove: a certificate was already issued.')
    else:
        reg.delete()
        messages.success(request, 'Registration removed.')
    return redirect('event_detail', pk=event_id)


@role_required(ADMIN, COORDINATOR)
@require_POST
def toggle_attendance(request, pk):
    reg = get_object_or_404(Registration.objects.select_related('event'), pk=pk)
    if request.user.role == COORDINATOR and reg.event.coordinator_id != request.user.id:
        raise PermissionDenied
    if reg.event.event_date > timezone.localdate():
        messages.error(request, 'Attendance cannot be recorded before the event date.')
    elif getattr(reg, 'certificate', None):
        messages.error(request, 'Attendance is locked because a certificate was already issued.')
    else:
        reg.attended = not reg.attended
        reg.save(update_fields=['attended'])
        messages.success(request, f"Attendance updated for {reg.participant}.")
    next_url = request.POST.get('next', '')
    if next_url and url_has_allowed_host_and_scheme(next_url, allowed_hosts={request.get_host()}):
        return redirect(next_url)
    return redirect('event_detail', pk=reg.event_id)


def _filtered_registrations(request):
    """Return registrations visible to the user, filtered by search query and event."""
    qs = Registration.objects.select_related('event', 'participant', 'certificate').order_by(
        '-event__event_date', 'participant__last_name', 'participant__first_name'
    )
    if request.user.role == COORDINATOR:
        qs = qs.filter(event__coordinator=request.user)
    q = request.GET.get('q', '').strip()
    event_id = parse_int(request.GET.get('event'))
    if q:
        qs = qs.filter(
            Q(participant__first_name__icontains=q)
            | Q(participant__last_name__icontains=q)
            | Q(participant__email__icontains=q)
            | Q(event__name__icontains=q)
        )
    if event_id is not None:
        qs = qs.filter(event_id=event_id)
    return qs


@role_required(ADMIN, COORDINATOR)
def attendance_list(request):
    """Dedicated page to view and toggle participant attendance across assigned events."""
    registrations = _filtered_registrations(request)
    status = request.GET.get('status')
    if status == 'attended':
        registrations = registrations.filter(attended=True)
    elif status == 'absent':
        registrations = registrations.filter(attended=False)
    return render(request, 'certificates/attendance_list.html', {
        'registrations': registrations,
        'events': events_for(request.user),
    })


@role_required(ADMIN, COORDINATOR)
def eligibility_list(request):
    """Dedicated page listing attendees who are eligible for certification."""
    registrations = _filtered_registrations(request).filter(attended=True)
    cert_status = request.GET.get('cert_status')
    if cert_status == 'pending':
        registrations = registrations.filter(certificate__isnull=True)
    elif cert_status == 'issued':
        registrations = registrations.filter(certificate__isnull=False)
    return render(request, 'certificates/eligibility_list.html', {
        'registrations': registrations,
        'events': events_for(request.user),
    })


# ---------- certificates (core feature) ----------
@role_required(ADMIN)
def certificate_issue(request):
    """Pick an event, then see who is eligible (attended and no certificate yet)."""
    event, eligible = None, []
    event_id = parse_int(request.GET.get('event'))      # 'abc' no longer crashes
    if event_id is not None:
        event = get_object_or_404(Event, pk=event_id)
        eligible = event.registrations.filter(
            attended=True, certificate__isnull=True).select_related('participant')
    return render(request, 'certificates/certificate_issue.html', {
        'events': Event.objects.all(), 'event': event, 'eligible': eligible})


@role_required(ADMIN)
@require_POST
def issue_certificate(request, reg_id):
    try:
        with transaction.atomic():
            # lock the row so two simultaneous clicks cannot both issue
            reg = get_object_or_404(
                Registration.objects.select_for_update(of=('self',)).select_related('event', 'participant'),
                pk=reg_id)
            back = f"{reverse('certificate_issue')}?event={reg.event_id}"

            if not reg.attended:
                messages.error(request, f"{reg.participant} is not eligible (no attendance recorded).")
                return redirect(back)
            if reg.event.event_date > timezone.localdate():
                messages.error(request, 'Certificates cannot be issued before the event date.')
                return redirect(back)
            if Certificate.objects.filter(registration=reg).exists():
                messages.error(request, f"Duplicate blocked: {reg.participant} already has a certificate.")
                return redirect(back)

            cert = Certificate.objects.create(registration=reg, issued_by=request.user)
    except IntegrityError:
        messages.error(request, 'Duplicate blocked by the database.')
        return redirect('certificate_issue')

    messages.success(request, f"Certificate {cert.certificate_number} issued to {reg.participant}.")
    return redirect('certificate_detail', pk=cert.pk)

class CertificateListView(RoleMixin, ListView):
    allowed_roles = (ADMIN, ADVISER)
    template_name = 'certificates/certificate_list.html'
    context_object_name = 'certificates'

    def get_queryset(self):
        qs = Certificate.objects.select_related(
            'registration__participant', 'registration__event', 'issued_by')
        q = self.request.GET.get('q', '').strip()
        event = parse_int(self.request.GET.get('event'))
        status = self.request.GET.get('status')
        if q:
            qs = qs.filter(
                Q(certificate_number__icontains=q) |
                Q(registration__participant__first_name__icontains=q) |
                Q(registration__participant__last_name__icontains=q))
        if event is not None:
            qs = qs.filter(registration__event_id=event)
        if status in Certificate.ClaimStatus.values:
            qs = qs.filter(claim_status=status)
        return qs

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx['events'] = Event.objects.all()
        ctx['statuses'] = Certificate.ClaimStatus.choices
        return ctx


class CertificateDetailView(RoleMixin, DetailView):
    allowed_roles = (ADMIN, ADVISER)
    model = Certificate
    template_name = 'certificates/certificate_detail.html'
    context_object_name = 'cert'
    
    def get_queryset(self):
        return Certificate.objects.select_related(
            'registration__participant', 'registration__event', 'issued_by')

class CertificateUpdateView(AdminOnlyMixin, SuccessMessageMixin, UpdateView):
    model = Certificate
    form_class = CertificateForm
    template_name = 'form.html'
    success_message = 'Certificate updated.'
    extra_context = {'title': 'Update Claim Status', 'back_url': reverse_lazy('certificate_list')}

    def get_success_url(self):
        return reverse('certificate_detail', args=[self.object.pk])


class CertificateDeleteView(AdminOnlyMixin, DeleteView):
    model = Certificate
    template_name = 'confirm_delete.html'
    success_url = reverse_lazy('certificate_list')
    extra_context = {'back_url': reverse_lazy('certificate_list')}

    def form_valid(self, form):
        if self.object.claim_status == Certificate.ClaimStatus.CLAIMED:
            messages.error(self.request, 'A claimed certificate cannot be voided.')
            return redirect('certificate_detail', pk=self.object.pk)
        response = super().form_valid(form)
        messages.success(self.request, 'Certificate voided.')
        return response