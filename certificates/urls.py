from django.urls import path
from . import views

urlpatterns = [
    path('events/', views.EventListView.as_view(), name='event_list'),
    path('events/add/', views.EventCreateView.as_view(), name='event_create'),
    path('events/<int:pk>/', views.EventDetailView.as_view(), name='event_detail'),
    path('events/<int:pk>/edit/', views.EventUpdateView.as_view(), name='event_update'),
    path('events/<int:pk>/delete/', views.EventDeleteView.as_view(), name='event_delete'),
    path('events/<int:event_id>/register/', views.register_participant, name='register_participant'),
    path('registrations/<int:pk>/attendance/', views.toggle_attendance, name='toggle_attendance'),
    path('registrations/<int:pk>/remove/', views.remove_registration, name='remove_registration'),
    path('attendance/', views.attendance_list, name='attendance_list'),
    path('eligibility/', views.eligibility_list, name='eligibility_list'),

    path('participants/', views.ParticipantListView.as_view(), name='participant_list'),
    path('participants/add/', views.ParticipantCreateView.as_view(), name='participant_create'),
    path('participants/<int:pk>/edit/', views.ParticipantUpdateView.as_view(), name='participant_update'),
    path('participants/<int:pk>/delete/', views.ParticipantDeleteView.as_view(), name='participant_delete'),

    path('certificates/', views.CertificateListView.as_view(), name='certificate_list'),
    path('certificates/issue/', views.certificate_issue, name='certificate_issue'),
    path('certificates/issue/<int:reg_id>/', views.issue_certificate, name='issue_certificate'),
    path('certificates/<int:pk>/', views.CertificateDetailView.as_view(), name='certificate_detail'),
    path('certificates/<int:pk>/edit/', views.CertificateUpdateView.as_view(), name='certificate_update'),
    path('certificates/<int:pk>/delete/', views.CertificateDeleteView.as_view(), name='certificate_delete'),
]