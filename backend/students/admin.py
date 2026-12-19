from django.contrib.admin import AdminSite
from .models import Department, Student, Course, UserProfile


class CampusAdminSite(AdminSite):
    def has_permission(self, request):
        user = request.user
        profile = getattr(user, "campus_profile", None)
        return (
            super().has_permission(request)
            and user.is_superuser
            and profile is not None
            and profile.role == "admin"
        )


campus_admin_site = CampusAdminSite(name="campus_admin")
campus_admin_site.register(Department)
campus_admin_site.register(Student)
campus_admin_site.register(Course)
campus_admin_site.register(UserProfile)