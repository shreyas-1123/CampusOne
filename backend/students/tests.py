import json

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import Client, RequestFactory, TestCase, override_settings
from django.urls import resolve

from .admin import campus_admin_site
from .models import Attendance, Course, Department, Examination, Student, UserProfile


class StudentApiTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(
            username="admin",
            password="Secure-test-password-2026",
            is_staff=True,
            is_superuser=True,
        )
        self.client.force_login(self.user)
        self.department = Department.objects.create(
            department_name="Computer Science",
        )
        self.student_data = {
            "first_name": "Avery",
            "last_name": "Student",
            "email": "avery@example.test",
            "phone": "555-0100",
            "gender": "Other",
            "date_of_birth": "2005-04-12",
            "city": "Example City",
            "admission_date": "2026-08-01",
            "status": "Active",
            "department": self.department.department_name,
        }

    def test_create_and_update_student_are_reflected_in_list(self):
        response = self.client.post(
            "/api/students/add/",
            data=json.dumps(self.student_data),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 201)
        student_id = response.json()["student_id"]
        self.assertEqual(Student.objects.count(), 1)

        updated_data = {**self.student_data, "first_name": "Updated"}
        response = self.client.put(
            f"/api/students/update/{student_id}/",
            data=json.dumps(updated_data),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 200)

        response = self.client.get("/api/students/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()[0]["first_name"], "Updated")
        self.assertEqual(response.json()[0]["student_id"], student_id)

    def test_posting_to_student_list_is_rejected(self):
        response = self.client.post(
            "/api/students/",
            data=json.dumps(self.student_data),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 405)
        self.assertEqual(Student.objects.count(), 0)

    def test_student_api_requires_authentication(self):
        self.client.logout()

        response = self.client.get("/api/students/")

        self.assertEqual(response.status_code, 401)

    def test_unlinked_student_accounts_only_see_their_own_records(self):
        user = get_user_model().objects.create_user(
            username="regular-user",
            password="Secure-test-password-2026",
        )
        self.client.force_login(user)

        response = self.client.get("/api/students/")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), [])

    def test_invalid_student_choices_are_rejected(self):
        invalid_data = {**self.student_data, "gender": "unknown"}

        response = self.client.post(
            "/api/students/add/",
            data=json.dumps(invalid_data),
            content_type="application/json",
        )

        self.assertEqual(response.status_code, 400)
        self.assertEqual(Student.objects.count(), 0)

    def test_staff_login_uses_django_credentials(self):
        response = self.client.post(
            "/api/auth/login/",
            data=json.dumps({
                "username": "admin",
                "password": "Secure-test-password-2026",
                "role": "admin",
            }),
            content_type="application/json",
        )

        self.assertEqual(response.status_code, 200)
        self.assertTrue(self.client.get("/api/auth/session/").json()["authenticated"])

    def test_remember_me_controls_browser_session_expiry(self):
        user = get_user_model().objects.create_user(
            username="session-student",
            password="Secure-test-password-2026",
        )
        for remember_me, expires_on_close in ((False, True), (True, False)):
            with self.subTest(remember_me=remember_me):
                self.client.logout()
                response = self.client.post(
                    "/api/auth/login/",
                    data=json.dumps({
                        "username": user.username,
                        "password": "Secure-test-password-2026",
                        "role": "student",
                        "remember_me": remember_me,
                    }),
                    content_type="application/json",
                )
                self.assertEqual(response.status_code, 200)
                self.assertEqual(
                    self.client.session.get_expire_at_browser_close(),
                    expires_on_close,
                )

    def test_mutation_requires_csrf_token(self):
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.user)
        client.get("/")

        response = client.post(
            "/api/students/add/",
            data=json.dumps(self.student_data),
            content_type="application/json",
        )

        self.assertEqual(response.status_code, 403)
        self.assertEqual(Student.objects.count(), 0)


class AcademicRecordApiTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(
            username="admin",
            password="Secure-test-password-2026",
            is_staff=True,
            is_superuser=True,
        )
        self.client.force_login(self.user)

    def test_create_apis_persist_records_for_list_endpoints(self):
        department = Department.objects.create(department_name="Science")
        course = Course.objects.create(
            course_name="Physics",
            course_code="PHY-101",
            course_duration="One semester",
            department=department,
        )

        records = [
            (
                "/api/departments/add/",
                {"name": "Mathematics"},
                "/api/departments/",
                "name",
                "Mathematics",
            ),
            (
                "/api/courses/add/",
                {
                    "name": "Chemistry",
                    "code": "CHEM-101",
                    "duration": "One semester",
                    "dept": department.department_name,
                },
                "/api/courses/",
                "name",
                "Chemistry",
            ),
            (
                "/api/attendance/add/",
                {
                    "student": "Avery Student",
                    "date": "2026-08-02",
                    "course": course.course_name,
                    "status": "Present",
                },
                "/api/attendance/",
                "student",
                "Avery Student",
            ),
            (
                "/api/examinations/add/",
                {
                    "name": "Midterm",
                    "course": course.course_name,
                    "date": "2026-09-02",
                    "status": "Upcoming",
                },
                "/api/examinations/",
                "name",
                "Midterm",
            ),
        ]

        for create_url, data, list_url, field, expected in records:
            with self.subTest(create_url=create_url):
                response = self.client.post(
                    create_url,
                    data=json.dumps(data),
                    content_type="application/json",
                )
                self.assertEqual(response.status_code, 201)
                listed_records = self.client.get(list_url).json()
                self.assertIn(expected, [record[field] for record in listed_records])

        self.assertEqual(Course.objects.filter(course_name="Chemistry").count(), 1)
        self.assertEqual(Attendance.objects.count(), 1)
        self.assertEqual(Examination.objects.count(), 1)


def create_demo_user(username, role):
    User = get_user_model()
    is_admin = role == "admin"
    user = User.objects.create_user(
        username=username,
        password="demo-test-password",
        is_staff=is_admin,
        is_superuser=is_admin,
    )
    profile = UserProfile.objects.get(user=user)
    if profile.role != role:
        profile.role = role
        profile.save(update_fields=["role"])
    return user


class RoleAuthorizationTests(TestCase):
    def setUp(self):
        self.department = Department.objects.create(department_name="Arts")
        self.student = Student.objects.create(
            first_name="Jordan",
            last_name="Demo",
            email="jordan@example.test",
            gender="Other",
            admission_date="2026-08-01",
            department=self.department,
        )
        self.other_student = Student.objects.create(
            first_name="Taylor",
            last_name="Other",
            email="taylor@example.test",
            gender="Other",
            admission_date="2026-08-01",
            department=self.department,
        )
        Attendance.objects.create(
            student=self.student,
            student_name="Jordan Demo",
            attendance_date="2026-08-02",
            course_name="Art",
            status="Present",
        )
        Attendance.objects.create(
            student=self.other_student,
            student_name="Taylor Other",
            attendance_date="2026-08-02",
            course_name="Art",
            status="Absent",
        )

    def test_teacher_can_mark_attendance_and_manage_examinations_but_not_admin_data(self):
        self.client.force_login(create_demo_user("teacher", "teacher"))

        self.assertEqual(self.client.get("/api/students/").status_code, 200)
        self.assertEqual(self.client.get("/api/departments/").status_code, 200)
        self.assertEqual(self.client.get("/api/courses/").status_code, 200)
        self.assertEqual(self.client.get("/admin/").status_code, 302)
        self.assertEqual(
            self.client.delete(f"/api/students/delete/{self.student.pk}/").status_code,
            403,
        )
        self.assertEqual(
            self.client.post(
                "/api/departments/add/",
                data=json.dumps({"name": "New department"}),
                content_type="application/json",
            ).status_code,
            403,
        )
        attendance_response = self.client.post(
            "/api/attendance/add/",
            data=json.dumps({
                "student": "Jordan Demo",
                "date": "2026-08-03",
                "course": "Art",
                "status": "Present",
            }),
            content_type="application/json",
        )
        self.assertEqual(attendance_response.status_code, 201)
        self.assertEqual(Attendance.objects.filter(student=self.student).count(), 2)

        exam_response = self.client.post(
            "/api/examinations/add/",
            data=json.dumps({
                "name": "Midterm",
                "course": "Art",
                "date": "2026-09-01",
                "status": "Upcoming",
            }),
            content_type="application/json",
        )
        self.assertEqual(exam_response.status_code, 201)
        examination_id = exam_response.json()["id"]
        self.assertEqual(self.client.get("/api/examinations/").status_code, 200)
        update_response = self.client.put(
            f"/api/examinations/update/{examination_id}/",
            data=json.dumps({
                "name": "Midterm Updated",
                "course": "Art",
                "date": "2026-09-01",
                "status": "Upcoming",
            }),
            content_type="application/json",
        )
        self.assertEqual(update_response.status_code, 200)
        self.assertEqual(
            self.client.delete(f"/api/examinations/delete/{examination_id}/").status_code,
            200,
        )

    def test_only_superusers_with_admin_role_can_access_django_admin(self):
        request = RequestFactory().get("/admin/")
        request.user = create_demo_user("teacher", "teacher")
        self.assertFalse(campus_admin_site.has_permission(request))

        request.user = get_user_model().objects.create_superuser(
            username="site-owner",
            email="site-owner@example.test",
            password="Secure-test-password-2026",
        )
        self.assertTrue(campus_admin_site.has_permission(request))

        request.user = get_user_model().objects.create_user(
            username="staff-member",
            password="Secure-test-password-2026",
            is_staff=True,
        )
        self.assertFalse(campus_admin_site.has_permission(request))

    def test_dashboard_routes_require_authentication_and_match_role(self):
        response = self.client.get("/admin/dashboard/")
        self.assertRedirects(response, "/admin/login/", fetch_redirect_response=False)

        self.client.force_login(create_demo_user("teacher", "teacher"))
        response = self.client.get("/admin/dashboard/")
        self.assertRedirects(response, "/teacher/dashboard/", fetch_redirect_response=False)

        response = self.client.get("/teacher/dashboard/")
        self.assertEqual(response.status_code, 200)

    def test_signup_page_is_not_a_public_route_and_google_uses_allauth(self):
        self.assertEqual(self.client.get("/signup/").status_code, 404)
        self.assertEqual(resolve("/accounts/google/login/").url_name, "google_login")

    def test_public_signup_creates_student_account_that_can_sign_in(self):
        response = self.client.post(
            "/api/auth/signup/",
            data=json.dumps({
                "username": "new-student",
                "email": "new-student@example.test",
                "first_name": "New",
                "last_name": "Student",
                "password": "Student-Signup-Pass-2026!",
                "role": "admin",
            }),
            content_type="application/json",
        )

        self.assertEqual(response.status_code, 201)
        user = get_user_model().objects.get(username="new-student")
        self.assertEqual(user.campus_profile.role, "student")
        self.assertFalse(user.is_staff)
        self.assertFalse(user.is_superuser)
        self.assertIsNone(user.campus_profile.student)
        self.assertEqual(response.json()["role"], "student")

        response = self.client.post(
            "/api/auth/login/",
            data=json.dumps({
                "username": "new-student",
                "password": "Student-Signup-Pass-2026!",
                "role": "student",
            }),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(self.client.get("/api/auth/session/").json()["role"], "student")
        self.assertEqual(self.client.get("/student/dashboard/").status_code, 200)

    def test_public_signup_rejects_duplicate_email_and_weak_password(self):
        get_user_model().objects.create_user(
            username="existing-student",
            email="jordan@example.test",
            password="Existing-account-password-2026!",
        )
        payload = {
            "username": "another-student",
            "email": "jordan@example.test",
            "first_name": "Another",
            "last_name": "Student",
            "password": "Student-Signup-Pass-2026!",
        }
        response = self.client.post(
            "/api/auth/signup/",
            data=json.dumps(payload),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 409)

        payload.update(username="weak-password-student", email="weak@example.test", password="password")
        response = self.client.post(
            "/api/auth/signup/",
            data=json.dumps(payload),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 400)
        self.assertFalse(get_user_model().objects.filter(username="weak-password-student").exists())

    def test_public_signup_requires_csrf_token(self):
        client = Client(enforce_csrf_checks=True)
        login_page = client.get("/student/login/")
        csrf_token = login_page.cookies["csrftoken"].value

        response = client.post(
            "/api/auth/signup/",
            data=json.dumps({
                "username": "csrf-student",
                "email": "csrf-student@example.test",
                "first_name": "CSRF",
                "last_name": "Student",
                "password": "Student-Signup-Pass-2026!",
            }),
            content_type="application/json",
            HTTP_X_CSRFTOKEN=csrf_token,
        )

        self.assertEqual(response.status_code, 201)

    def test_student_can_only_read_linked_profile_and_attendance(self):
        user = create_demo_user("student", "student")
        user.campus_profile.student = self.student
        user.campus_profile.save(update_fields=["student"])
        self.client.force_login(user)

        profile = self.client.get("/api/students/me/")
        self.assertEqual(profile.status_code, 200)
        self.assertEqual(profile.json()["student"]["student_id"], self.student.pk)

        students = self.client.get("/api/students/").json()
        self.assertEqual([row["student_id"] for row in students], [self.student.pk])
        attendance = self.client.get("/api/attendance/").json()
        self.assertEqual([row["student"] for row in attendance], ["Jordan Demo"])
        self.assertEqual(self.client.get("/api/courses/").json(), [])
        self.assertEqual(self.client.get("/api/departments/").status_code, 403)
        self.assertEqual(
            self.client.delete(f"/api/students/delete/{self.student.pk}/").status_code,
            403,
        )
        self.assertEqual(
            self.client.post(
                "/api/attendance/add/",
                data=json.dumps({
                    "student": "Jordan Demo",
                    "date": "2026-08-04",
                    "course": "Art",
                    "status": "Present",
                }),
                content_type="application/json",
            ).status_code,
            403,
        )

    def test_privileged_login_uses_django_role_and_rejects_role_mismatch(self):
        admin = create_demo_user("admin", "admin")
        admin.set_password("admin123")
        admin.save()
        response = self.client.post(
            "/api/auth/login/",
            data=json.dumps({"username": "admin", "password": "admin123", "role": "student"}),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 403)

        response = self.client.post(
            "/api/auth/login/",
            data=json.dumps({"username": "unlisted-user", "password": "anything", "role": "admin"}),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 400)

        site_owner = get_user_model().objects.create_superuser(
            username="different-admin-name",
            email="different-admin@example.test",
            password="Secure-test-password-2026",
        )
        response = self.client.post(
            "/api/auth/login/",
            data=json.dumps({
                "username": site_owner.username,
                "password": "Secure-test-password-2026",
                "role": "admin",
            }),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 200)


class DemoAccountCommandTests(TestCase):
    @override_settings(DEBUG=True)
    def test_command_creates_hashed_demo_credentials_without_resetting_passwords(self):
        call_command("setup_demo_accounts", verbosity=0)

        User = get_user_model()
        expected = {
            "admin": ("admin123", "admin", True),
            "teacher": ("teacher123", "teacher", False),
            "student": ("student123", "student", False),
        }
        for username, (password, role, is_staff) in expected.items():
            with self.subTest(username=username):
                user = User.objects.get(username=username)
                self.assertTrue(user.check_password(password))
                self.assertEqual(user.campus_profile.role, role)
                self.assertEqual(user.is_staff, is_staff)

        student = User.objects.get(username="student")
        student.set_password("changed-locally")
        student.save()
        call_command("setup_demo_accounts", verbosity=0)
        student.refresh_from_db()
        self.assertTrue(student.check_password("changed-locally"))

    @override_settings(DEBUG=False)
    def test_command_refuses_to_create_demo_accounts_outside_debug(self):
        with self.assertRaises(CommandError):
            call_command("setup_demo_accounts", verbosity=0)


class LoginPageTests(TestCase):
    @override_settings(DEBUG=True)
    def test_role_login_pages_show_demo_credentials_and_role_selector(self):
        for role in ("admin", "teacher", "student"):
            with self.subTest(role=role):
                response = self.client.get(f"/{role}/login/")
                self.assertEqual(response.status_code, 200)
                self.assertContains(response, "CampusOne - Student Management System")
                self.assertContains(response, 'aria-label="Show password"')
                self.assertContains(response, "Remember me")
                self.assertContains(response, "Forgot password?")
                self.assertNotContains(response, "Continue with Google")
                if role == "student":
                    self.assertContains(response, "Create account")
                    self.assertContains(response, "Create a student account")
                else:
                    self.assertContains(response, 'class="demo-auth-button hidden"')
                self.assertContains(response, "admin / admin123")
                self.assertContains(response, "teacher / teacher123")
                self.assertContains(response, "student / student123")
                self.assertContains(response, f'data-role="{role}"')

    @override_settings(
        GOOGLE_OAUTH_ENABLED=True,
        SOCIALACCOUNT_PROVIDERS={
            "google": {
                "APP": {
                    "client_id": "test-client-id",
                    "secret": "test-client-secret",
                    "key": "",
                },
                "SCOPE": ["profile", "email"],
            },
        },
    )
    def test_google_sign_in_is_linked_only_from_student_login(self):
        response = self.client.get("/student/login/")
        self.assertContains(response, "Continue with Google")
        self.assertContains(response, "/accounts/google/login/")

        for role in ("admin", "teacher"):
            with self.subTest(role=role):
                response = self.client.get(f"/{role}/login/")
                self.assertNotContains(response, "Continue with Google")

    @override_settings(DEBUG=False)
    def test_production_login_page_does_not_render_demo_credentials(self):
        response = self.client.get("/student/login/")

        self.assertEqual(response.status_code, 200)
        self.assertNotContains(response, "admin / admin123")
        self.assertNotContains(response, "teacher / teacher123")
        self.assertNotContains(response, "student / student123")
        self.assertContains(response, "Create a student account")
