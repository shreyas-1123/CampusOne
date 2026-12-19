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

from django.urls import path, include
from django.views.decorators.csrf import ensure_csrf_cookie
from students.admin import campus_admin_site
from students import views as student_views

urlpatterns = [
    path('', ensure_csrf_cookie(student_views.login_page), name='home'),
    path('student/login/', ensure_csrf_cookie(student_views.login_page), {'role': 'student'}, name='student_login'),
    path('teacher/login/', ensure_csrf_cookie(student_views.login_page), {'role': 'teacher'}, name='teacher_login'),
    path('admin/login/', ensure_csrf_cookie(student_views.login_page), {'role': 'admin'}, name='admin_login'),
    path('admin/dashboard/', ensure_csrf_cookie(student_views.role_dashboard), {'role': 'admin'}, name='admin_dashboard'),
    path('teacher/dashboard/', ensure_csrf_cookie(student_views.role_dashboard), {'role': 'teacher'}, name='teacher_dashboard'),
    path('student/dashboard/', ensure_csrf_cookie(student_views.role_dashboard), {'role': 'student'}, name='student_dashboard'),
    path('accounts/', include('allauth.urls')),
    path('admin/', campus_admin_site.urls),
    path('api/', include('students.urls')),
]