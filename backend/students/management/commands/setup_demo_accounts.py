from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from students.models import Student, UserProfile


DEMO_ACCOUNTS = (
    ("admin", "admin123", "admin"),
    ("teacher", "teacher123", "teacher"),
    ("student", "student123", "student"),
)


class Command(BaseCommand):
    help = "Create the CampusOne demo accounts for local development."

    def add_arguments(self, parser):
        parser.add_argument(
            "--student-id",
            type=int,
            help="Link the student demo account to this existing student record.",
        )

    @transaction.atomic
    def handle(self, *args, **options):
        if not settings.DEBUG:
            raise CommandError("Demo accounts can only be created when DJANGO_DEBUG=true.")

        student = None
        if options["student_id"] is not None:
            try:
                student = Student.objects.get(pk=options["student_id"])
            except Student.DoesNotExist as error:
                raise CommandError("The requested student record does not exist.") from error

        User = get_user_model()
        for username, password, role in DEMO_ACCOUNTS:
            user = User.objects.filter(username=username).first()
            if user is None:
                is_admin = role == "admin"
                user = User.objects.create_user(
                    username=username,
                    password=password,
                    is_staff=is_admin,
                    is_superuser=is_admin,
                )
                profile = UserProfile.objects.get(user=user)
                if profile.role != role:
                    profile.role = role
                    profile.save(update_fields=["role"])
                self.stdout.write(f"Created {role} demo account.")
            else:
                profile = getattr(user, "campus_profile", None)
                expected_staff = role == "admin"
                if (
                    profile is None
                    or profile.role != role
                    or user.is_staff != expected_staff
                    or user.is_superuser != expected_staff
                ):
                    raise CommandError(
                        f"Username '{username}' already exists with a different role or access level; "
                        "it was not changed."
                    )
                self.stdout.write(f"Kept existing {role} demo account; password was not changed.")

        if student is not None:
            profile = UserProfile.objects.get(user__username="student")
            assigned_profile = UserProfile.objects.filter(student=student).exclude(pk=profile.pk).first()
            if assigned_profile is not None:
                raise CommandError("That student record is already linked to another account.")
            if profile.student_id not in (None, student.pk):
                raise CommandError("The student demo account is already linked to a different student record.")
            profile.student = student
            profile.save(update_fields=["student"])
            self.stdout.write(f"Linked student demo account to student record {student.pk}.")
