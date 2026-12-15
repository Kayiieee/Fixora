"""
URL configuration for config project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/6.1/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""
from django.contrib import admin
from django.contrib.auth.views import LogoutView
from django.urls import include, path
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView
from rest_framework.routers import SimpleRouter

from accounts.api import MobileLoginView, MobileLogoutView, MobileProfileView, MobileRefreshView, MobileRegisterView
from accounts.technicians import TechnicianViewSet
from accounts.views import AdministratorLoginView, administrator_profile, application_home, download_android_apk, reviewer_demo_accounts
from facilities.api import BuildingViewSet, CategoryViewSet, RoomViewSet
from maintenance.api import RequestViewSet
from maintenance.views import dashboard, reports, request_attachment, request_detail
from notifications.api import NotificationViewSet
from maintenance.monitoring import CompletedReportView, PendingReportView, WorkloadReportView, TurnaroundReportView, AuditReportView

directory_router = SimpleRouter()
directory_router.register('buildings', BuildingViewSet, basename='building')
directory_router.register('categories', CategoryViewSet, basename='category')
directory_router.register('users', TechnicianViewSet, basename='technician')
directory_router.register('requests', RequestViewSet, basename='request')
directory_router.register('notifications', NotificationViewSet, basename='notification')

urlpatterns = [
    path('', application_home, name='application-home'),
    path('api/v1/reports/pending/', PendingReportView.as_view(), name='report-pending'),
    path('api/v1/reports/completed/', CompletedReportView.as_view(), name='report-completed'),
    path('api/v1/reports/workload/', WorkloadReportView.as_view(), name='report-workload'),
    path('api/v1/reports/turnaround/', TurnaroundReportView.as_view(), name='report-turnaround'),
    path('api/v1/audit/', AuditReportView.as_view(), name='audit-report'),
    path('api/v1/schema/', SpectacularAPIView.as_view(), name='schema'),
    path('api/v1/docs/', SpectacularSwaggerView.as_view(url_name='schema'), name='swagger-ui'),
    path('operations/', dashboard, name='operations-dashboard'),
    path('operations/reports/', reports, name='operations-reports'),
    path('operations/requests/<int:pk>/', request_detail, name='operations-request-detail'),
    path('operations/requests/<int:pk>/attachments/<int:file_id>/', request_attachment, name='operations-request-attachment'),
    path(
        'operations/requests/<int:pk>/attachments/<int:file_id>/preview/',
        request_attachment, {'preview': True}, name='operations-request-attachment-preview',
    ),
    path('admin/', admin.site.urls),
    path('accounts/login/', AdministratorLoginView.as_view(), name='administrator_login'),
    path('accounts/login/reviewer/', reviewer_demo_accounts, name='reviewer-demo-accounts'),
    path('downloads/fixora.apk', download_android_apk, name='android-apk-download'),
    path('accounts/logout/', LogoutView.as_view(), name='administrator_logout'),
    path('accounts/profile/', administrator_profile, name='administrator_profile'),
    path('api/v1/auth/login/', MobileLoginView.as_view(), name='mobile_login'),
    path('api/v1/auth/register/', MobileRegisterView.as_view(), name='mobile_register'),
    path('api/v1/auth/refresh/', MobileRefreshView.as_view(), name='mobile_refresh'),
    path('api/v1/auth/logout/', MobileLogoutView.as_view(), name='mobile_logout'),
    path('api/v1/me/', MobileProfileView.as_view(), name='mobile_profile'),
    path('api/v1/', include(directory_router.urls)),
    path(
        'api/v1/buildings/<int:building_pk>/rooms/',
        RoomViewSet.as_view({'get': 'list', 'post': 'create'}),
        name='building-room-list',
    ),
    path(
        'api/v1/rooms/<int:pk>/',
        RoomViewSet.as_view({'get': 'retrieve', 'patch': 'partial_update', 'delete': 'destroy'}),
        name='room-detail',
    ),
]
