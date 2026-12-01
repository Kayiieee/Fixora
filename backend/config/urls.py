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
from django.urls import path

from accounts.api import MobileLoginView, MobileLogoutView, MobileProfileView, MobileRefreshView
from accounts.views import AdministratorLoginView, administrator_profile

urlpatterns = [
    path('admin/', admin.site.urls),
    path('accounts/login/', AdministratorLoginView.as_view(), name='administrator_login'),
    path('accounts/logout/', LogoutView.as_view(), name='administrator_logout'),
    path('accounts/profile/', administrator_profile, name='administrator_profile'),
    path('api/v1/auth/login/', MobileLoginView.as_view(), name='mobile_login'),
    path('api/v1/auth/refresh/', MobileRefreshView.as_view(), name='mobile_refresh'),
    path('api/v1/auth/logout/', MobileLogoutView.as_view(), name='mobile_logout'),
    path('api/v1/me/', MobileProfileView.as_view(), name='mobile_profile'),
]
