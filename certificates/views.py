from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin, UserPassesTestMixin
from django.contrib.messages.views import SuccessMessageMixin
from django.core.exceptions import PermissionDenied
from django.db.models import ProtectedError, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse, reverse_lazy
from django.views.decorators.http import require_POST
from django.views.generic import CreateView, DeleteView, DetailView, ListView, UpdateView

from accounts.decorators import role_required
from accounts.models import CustomUser
from .forms import EventForm, ParticipantForm, RegistrationForm
from .models import Event, Participant, Registration

ADMIN = CustomUser.Role.ADMIN
COORDINATOR = CustomUser.Role.COORDINATOR
ADVISER = CustomUser.Role.ADVISER


# ---------- helpers ----------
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
        ctx['registrations'] = self.object.registrations.select_related('participant')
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
            reg.save()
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
    if getattr(reg, 'certificate', None):
        messages.error(request, 'Attendance is locked because a certificate was already issued.')
    else:
        reg.attended = not reg.attended
        reg.save(update_fields=['attended'])
        messages.success(request, f"Attendance updated for {reg.participant}.")
    return redirect('event_detail', pk=reg.event_id)