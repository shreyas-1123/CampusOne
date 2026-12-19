import json
from functools import wraps

from django.conf import settings
from django.contrib.auth import authenticate, get_user_model, login, logout, password_validation
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.http import JsonResponse
from django.shortcuts import redirect, render
from django.views.decorators.http import require_GET, require_POST
from .models import Student, Department, Course, Attendance, Examination
from django.db.models import Count

DEMO_ROLES = {"admin": "admin", "teacher": "teacher", "student": "student"}
ROLE_LOGIN_PATHS = {
    "admin": "/admin/login/",
    "teacher": "/teacher/login/",
    "student": "/student/login/",
}
ROLE_DASHBOARD_PATHS = {
    "admin": "/admin/dashboard/",
    "teacher": "/teacher/dashboard/",
    "student": "/student/dashboard/",
}


def api_view(method, *allowed_roles):
    def decorate(view):
        @wraps(view)
        def wrapped(request, *args, **kwargs):
            if request.method != method:
                return JsonResponse({"error": f"{method} method required"}, status=405)
            if not request.user.is_authenticated:
                return JsonResponse({"error": "Authentication required"}, status=401)
            role = user_role(request.user)
            if not can_access_role(request.user, role) or role not in allowed_roles:
                return JsonResponse({"error": "You do not have permission to access this resource"}, status=403)
            return view(request, *args, **kwargs)
        return wrapped
    return decorate


def json_object(request):
    data = json.loads(request.body)
    if not isinstance(data, dict):
        raise TypeError("JSON body must be an object")
    return data


def save_validated(instance):
    instance.full_clean()
    instance.save()
    return instance


def user_role(user):
    profile = getattr(user, "campus_profile", None)
    if profile:
        return profile.role
    if user.is_superuser:
        return "admin"
    if user.is_staff:
        return "teacher"
    return "student"


def can_access_role(user, role):
    if user_role(user) != role:
        return False
    if role == "student":
        return not user.is_staff and not user.is_superuser
    if role == "teacher":
        return not user.is_superuser and (
            user.is_staff or DEMO_ROLES.get(user.get_username()) == "teacher"
        )
    return role == "admin" and user.is_superuser


def linked_student(user):
    profile = getattr(user, "campus_profile", None)
    return profile.student if profile else None


@require_GET
def login_page(request, role="student"):
    if role not in DEMO_ROLES.values():
        return redirect(ROLE_LOGIN_PATHS["student"])
    return render(request, "index.html", {
        "login_role": role,
        "show_demo_credentials": settings.DEBUG,
        "google_oauth_enabled": settings.GOOGLE_OAUTH_ENABLED,
    })


@require_GET
def role_dashboard(request, role):
    if role not in DEMO_ROLES.values():
        return redirect(ROLE_LOGIN_PATHS["student"])
    if not request.user.is_authenticated:
        return redirect(ROLE_LOGIN_PATHS[role])

    actual_role = user_role(request.user)
    if not can_access_role(request.user, actual_role):
        logout(request)
        return redirect(ROLE_LOGIN_PATHS[role])
    if actual_role != role:
        return redirect(ROLE_DASHBOARD_PATHS[actual_role])
    return render(request, "index.html", {
        "login_role": role,
        "show_demo_credentials": settings.DEBUG,
        "google_oauth_enabled": settings.GOOGLE_OAUTH_ENABLED,
    })


def student_for_name(name):
    normalized_name = name.strip().casefold()
    matches = [
        student for student in Student.objects.all()
        if f"{student.first_name} {student.last_name}".casefold() == normalized_name
    ]
    return matches[0] if len(matches) == 1 else None


@require_POST
def auth_login(request):
    try:
        data = json_object(request)
    except (json.JSONDecodeError, UnicodeDecodeError, TypeError):
        return JsonResponse({"error": "Invalid JSON request"}, status=400)

    if not isinstance(data, dict):
        return JsonResponse({"error": "Invalid login request"}, status=400)

    username = data.get("username", "")
    password = data.get("password", "")
    if not isinstance(username, str) or not isinstance(password, str):
        return JsonResponse({"error": "Invalid login request"}, status=400)
    username = username.strip()
    if not username:
        return JsonResponse({"error": "Username is required"}, status=400)
    requested_role = data.get("role", DEMO_ROLES.get(username, "student"))
    if requested_role not in DEMO_ROLES.values():
        return JsonResponse({"error": "A valid login role is required"}, status=400)
    remember_me = data.get("remember_me", False)
    if not isinstance(remember_me, bool):
        return JsonResponse({"error": "Invalid login request"}, status=400)
    user = authenticate(request, username=username, password=password)
    if user is None:
        return JsonResponse({"error": "Invalid username or password"}, status=400)
    role = user_role(user)
    if not can_access_role(user, requested_role):
        return JsonResponse({"error": f"This account cannot use the {requested_role} login"}, status=403)

    login(request, user, backend="django.contrib.auth.backends.ModelBackend")
    request.session.set_expiry(None if remember_me else 0)
    return JsonResponse({
        "username": user.get_username(),
        "name": user.get_full_name() or user.get_username(),
        "role": role,
    })


@require_POST
def auth_signup(request):
    try:
        data = json_object(request)
    except (json.JSONDecodeError, UnicodeDecodeError, TypeError):
        return JsonResponse({"error": "Invalid sign-up request"}, status=400)

    fields = ("username", "email", "first_name", "last_name", "password")
    if any(not isinstance(data.get(field), str) for field in fields):
        return JsonResponse({"error": "Complete all sign-up fields"}, status=400)

    username = data["username"].strip()
    email = data["email"].strip()
    first_name = data["first_name"].strip()
    last_name = data["last_name"].strip()
    password = data["password"]
    if not all((username, email, first_name, last_name, password)):
        return JsonResponse({"error": "Complete all sign-up fields"}, status=400)

    User = get_user_model()
    user = User(
        username=username,
        email=email,
        first_name=first_name,
        last_name=last_name,
        is_staff=False,
        is_superuser=False,
    )
    try:
        User._meta.get_field(User.USERNAME_FIELD).clean(username, user)
        User._meta.get_field("email").clean(email, user)
        User._meta.get_field("first_name").clean(first_name, user)
        User._meta.get_field("last_name").clean(last_name, user)
        password_validation.validate_password(password, user)
    except ValidationError as error:
        return JsonResponse({"error": " ".join(error.messages)}, status=400)

    if User.objects.filter(email__iexact=email).exists():
        return JsonResponse({"error": "An account with this email already exists"}, status=409)

    try:
        with transaction.atomic():
            created_user = User.objects.create_user(
                username=username,
                email=email,
                first_name=first_name,
                last_name=last_name,
                password=password,
                is_staff=False,
                is_superuser=False,
            )
    except IntegrityError:
        return JsonResponse({"error": "That username or email is already in use"}, status=409)

    return JsonResponse({
        "message": "Student account created. Sign in to continue.",
        "username": created_user.get_username(),
        "role": user_role(created_user),
    }, status=201)


@require_POST
def auth_logout(request):
    logout(request)
    return JsonResponse({"message": "Logged out"})


@require_GET
def auth_session(request):
    if (
        not request.user.is_authenticated
        or not can_access_role(request.user, user_role(request.user))
    ):
        if request.user.is_authenticated:
            logout(request)
        return JsonResponse({"authenticated": False})
    return JsonResponse({
        "authenticated": True,
        "username": request.user.get_username(),
        "name": request.user.get_full_name() or request.user.get_username(),
        "role": user_role(request.user),
    })


@api_view("GET", "admin", "teacher", "student")
def student_list(request):
    students = Student.objects.select_related('department').all()
    if user_role(request.user) == "student":
        student = linked_student(request.user)
        students = students.filter(pk=student.pk) if student else students.none()

    data = []

    for student in students:
        data.append({
            'student_id': student.student_id,
            'first_name': student.first_name,
            'last_name': student.last_name,
            'email': student.email,
            'phone': student.phone,
            'gender': student.gender,
            'date_of_birth': student.date_of_birth.isoformat() if student.date_of_birth else '',
            'city': student.city,
            'admission_date': student.admission_date.isoformat(),
            'status': student.status,
            'department': student.department.department_name if student.department else ''
        })

    return JsonResponse(data, safe=False)


@api_view("GET", "student")
def student_profile(request):
    student = linked_student(request.user)
    if student is None:
        return JsonResponse({"student": None})

    return JsonResponse({
        "student": {
            "student_id": student.student_id,
            "first_name": student.first_name,
            "last_name": student.last_name,
            "email": student.email,
            "phone": student.phone,
            "department": student.department.department_name if student.department else "",
        }
    })


@api_view("POST", "admin")
def add_student(request):
    if request.method != 'POST':
        return JsonResponse({'error': 'POST method required'}, status=405)

    try:
        data = json_object(request)

        department = None
        department_name = data.get('department') or ''
        if not isinstance(department_name, str):
            raise TypeError("Department must be a string")
        department_name = department_name.strip()

        if department_name:
            department = Department.objects.filter(
                department_name=department_name
            ).first()

            if not department:
                return JsonResponse(
                    {'error': 'Department not found'},
                    status=400
                )

        student = save_validated(Student(
            first_name=data['first_name'],
            last_name=data['last_name'],
            email=data['email'],
            phone=data.get('phone', ''),
            gender=data['gender'],
            date_of_birth=data.get('date_of_birth') or None,
            city=data.get('city', ''),
            admission_date=data['admission_date'],
            status=data.get('status', 'Active'),
            department=department
        ))

        return JsonResponse({
            'message': 'Student added successfully',
            'student_id': student.student_id
        }, status=201)

    except ValidationError:
        return JsonResponse({"error": "Invalid student data."}, status=400)
    except IntegrityError:
        return JsonResponse({"error": "A student with this email already exists."}, status=409)
    except (json.JSONDecodeError, KeyError, TypeError, ValueError):
        return JsonResponse({"error": "Invalid student data."}, status=400)


@api_view("PUT", "admin")
def update_student(request, student_id):
    if request.method != 'PUT':
        return JsonResponse({'error': 'PUT method required'}, status=405)

    try:
        data = json_object(request)
        student = Student.objects.get(student_id=student_id)

        department_name = data.get('department') or ''
        if not isinstance(department_name, str):
            raise TypeError("Department must be a string")
        department_name = department_name.strip()
        department = Department.objects.filter(
            department_name=department_name
        ).first() if department_name else None

        if department_name and not department:
            return JsonResponse({'error': 'Department not found'}, status=400)

        student.first_name = data['first_name']
        student.last_name = data['last_name']
        student.email = data['email']
        student.phone = data.get('phone', '')
        student.gender = data['gender']
        student.date_of_birth = data.get('date_of_birth') or None
        student.city = data.get('city', '')
        student.admission_date = data['admission_date']
        student.status = data.get('status', 'Active')
        student.department = department
        save_validated(student)

        return JsonResponse({'message': 'Student updated successfully'})

    except Student.DoesNotExist:
        return JsonResponse({'error': 'Student not found'}, status=404)
    except ValidationError:
        return JsonResponse({"error": "Invalid student data."}, status=400)
    except IntegrityError:
        return JsonResponse({"error": "A student with this email already exists."}, status=409)
    except (json.JSONDecodeError, KeyError, TypeError, ValueError):
        return JsonResponse({"error": "Invalid student data."}, status=400)


@api_view("DELETE", "admin")
def delete_student(request, student_id):
    if request.method != 'DELETE':
        return JsonResponse({'error': 'DELETE method required'}, status=405)

    try:
        student = Student.objects.get(student_id=student_id)
        student.delete()

        return JsonResponse({'message': 'Student deleted successfully'})

    except Student.DoesNotExist:
        return JsonResponse({'error': 'Student not found'}, status=404)


@api_view("GET", "admin", "teacher")
def department_list(request):
    departments = Department.objects.annotate(
        student_count=Count('students')
    )

    data = []

    for department in departments:
        data.append({
            'department_id': department.department_id,
            'name': department.department_name,
            'hod': department.hod_name,
            'location': department.location,
            'students': department.student_count
        })

    return JsonResponse(data, safe=False)


@api_view("POST", "admin")
def add_department(request):
    if request.method != 'POST':
        return JsonResponse({'error': 'POST method required'}, status=405)

    try:
        data = json_object(request)

        department = save_validated(Department(
            department_name=data['name'],
            hod_name=data.get('hod', ''),
            location=data.get('location', '')
        ))

        return JsonResponse({
            'message': 'Department added successfully',
            'department_id': department.department_id
        }, status=201)

    except ValidationError:
        return JsonResponse({"error": "Invalid department data."}, status=400)
    except IntegrityError:
        return JsonResponse({"error": "A department with this name already exists."}, status=409)
    except (json.JSONDecodeError, KeyError, TypeError, ValueError):
        return JsonResponse({"error": "Invalid department data."}, status=400)

@api_view("PUT", "admin")
def update_department(request, department_id):
    if request.method != 'PUT':
        return JsonResponse({'error': 'PUT method required'}, status=405)

    try:
        data = json_object(request)
        department = Department.objects.get(department_id=department_id)

        department.department_name = data['name']
        department.hod_name = data.get('hod', '')
        department.location = data.get('location', '')
        save_validated(department)

        return JsonResponse({'message': 'Department updated successfully'})

    except Department.DoesNotExist:
        return JsonResponse({'error': 'Department not found'}, status=404)
    except ValidationError:
        return JsonResponse({"error": "Invalid department data."}, status=400)
    except IntegrityError:
        return JsonResponse({"error": "A department with this name already exists."}, status=409)
    except (json.JSONDecodeError, KeyError, TypeError, ValueError):
        return JsonResponse({"error": "Invalid department data."}, status=400)

@api_view("DELETE", "admin")
def delete_department(request, department_id):
    if request.method != 'DELETE':
        return JsonResponse({'error': 'DELETE method required'}, status=405)

    try:
        department = Department.objects.get(department_id=department_id)
        department.delete()

        return JsonResponse({'message': 'Department deleted successfully'})

    except Department.DoesNotExist:
        return JsonResponse({'error': 'Department not found'}, status=404)
    except IntegrityError:
        return JsonResponse({"error": "This department still has dependent records."}, status=409)


# READ ALL COURSES
@api_view("GET", "admin", "teacher", "student")
def course_list(request):
    if user_role(request.user) == "student":
        return JsonResponse([], safe=False)

    courses = Course.objects.select_related('department').all()

    data = []

    for course in courses:
        data.append({
            'course_id': course.course_id,
            'name': course.course_name,
            'code': course.course_code,
            'dept': course.department.department_name,
            'duration': course.course_duration,
            'status': course.status
        })

    return JsonResponse(data, safe=False)


# ADD COURSE
@api_view("POST", "admin")
def add_course(request):
    if request.method == 'POST':
        try:
            data = json_object(request)

            department = Department.objects.get(
                department_name=data['dept']
            )

            course = save_validated(Course(
                course_name=data['name'],
                course_code=data['code'],
                course_duration=data['duration'],
                department=department,
                status=data.get('status', 'Active')
            ))

            return JsonResponse({
                'message': 'Course added successfully',
                'course_id': course.course_id
            }, status=201)

        except Department.DoesNotExist:
            return JsonResponse({
                'error': 'Selected department does not exist'
            }, status=400)

        except ValidationError:
            return JsonResponse({"error": "Invalid course data."}, status=400)
        except IntegrityError:
            return JsonResponse({"error": "A course with this code already exists."}, status=409)
        except (json.JSONDecodeError, KeyError, TypeError, ValueError):
            return JsonResponse({"error": "Invalid course data."}, status=400)

    return JsonResponse({'error': 'Invalid request'}, status=405)


# UPDATE COURSE
@api_view("PUT", "admin")
def update_course(request, course_id):
    if request.method == 'PUT':
        try:
            data = json_object(request)

            course = Course.objects.get(course_id=course_id)
            department = Department.objects.get(
                department_name=data['dept']
            )

            course.course_name = data['name']
            course.course_code = data['code']
            course.course_duration = data['duration']
            course.department = department
            course.status = data.get('status', 'Active')

            save_validated(course)

            return JsonResponse({
                'message': 'Course updated successfully'
            })

        except Course.DoesNotExist:
            return JsonResponse({'error': 'Course not found'}, status=404)

        except Department.DoesNotExist:
            return JsonResponse({
                'error': 'Selected department does not exist'
            }, status=400)

        except ValidationError:
            return JsonResponse({"error": "Invalid course data."}, status=400)
        except IntegrityError:
            return JsonResponse({"error": "A course with this code already exists."}, status=409)
        except (json.JSONDecodeError, KeyError, TypeError, ValueError):
            return JsonResponse({"error": "Invalid course data."}, status=400)

    return JsonResponse({'error': 'Invalid request'}, status=405)


# DELETE COURSE
@api_view("DELETE", "admin")
def delete_course(request, course_id):
    if request.method == 'DELETE':
        try:
            course = Course.objects.get(course_id=course_id)
            course.delete()

            return JsonResponse({
                'message': 'Course deleted successfully'
            })

        except Course.DoesNotExist:
            return JsonResponse({'error': 'Course not found'}, status=404)

    return JsonResponse({'error': 'Invalid request'}, status=405)


@api_view("GET", "admin", "teacher", "student")
def attendance_list(request):
    records = Attendance.objects.all().order_by('-attendance_date')
    if user_role(request.user) == "student":
        student = linked_student(request.user)
        records = records.filter(student=student) if student else records.none()

    data = [{
        'id': record.attendance_id,
        'student': record.student_name,
        'date': record.attendance_date.strftime('%Y-%m-%d'),
        'course': record.course_name,
        'status': record.status
    } for record in records]

    return JsonResponse(data, safe=False)


@api_view("POST", "admin", "teacher")
def add_attendance(request):
    if request.method == 'POST':
        try:
            data = json_object(request)

            record = save_validated(Attendance(
                student=student_for_name(data['student']),
                student_name=data['student'],
                attendance_date=data['date'],
                course_name=data['course'],
                status=data['status']
            ))

            return JsonResponse({
                'message': 'Attendance added successfully',
                'id': record.attendance_id
            }, status=201)

        except ValidationError:
            return JsonResponse({"error": "Invalid attendance data."}, status=400)
        except (json.JSONDecodeError, KeyError, TypeError, ValueError):
            return JsonResponse({"error": "Invalid attendance data."}, status=400)


@api_view("PUT", "admin")
def update_attendance(request, attendance_id):
    if request.method == 'PUT':
        try:
            data = json_object(request)

            record = Attendance.objects.get(
                attendance_id=attendance_id
            )

            record.student_name = data['student']
            record.student = student_for_name(data['student'])
            record.attendance_date = data['date']
            record.course_name = data['course']
            record.status = data['status']

            save_validated(record)

            return JsonResponse({
                'message': 'Attendance updated successfully'
            })

        except Attendance.DoesNotExist:
            return JsonResponse({'error': 'Attendance not found'}, status=404)

        except ValidationError:
            return JsonResponse({"error": "Invalid attendance data."}, status=400)
        except (json.JSONDecodeError, KeyError, TypeError, ValueError):
            return JsonResponse({"error": "Invalid attendance data."}, status=400)


@api_view("DELETE", "admin")
def delete_attendance(request, attendance_id):
    if request.method == 'DELETE':
        try:
            record = Attendance.objects.get(
                attendance_id=attendance_id
            )
            record.delete()

            return JsonResponse({
                'message': 'Attendance deleted successfully'
            })

        except Attendance.DoesNotExist:
            return JsonResponse({'error': 'Attendance not found'}, status=404)

@api_view("GET", "admin", "teacher", "student")
def examination_list(request):
    records = Examination.objects.all().order_by('-exam_date')

    data = [{
        'id': record.examination_id,
        'name': record.exam_name,
        'course': record.course_name,
        'date': record.exam_date.strftime('%Y-%m-%d'),
        'status': record.status
    } for record in records]

    return JsonResponse(data, safe=False)


@api_view("POST", "admin", "teacher")
def add_examination(request):
    if request.method == 'POST':
        try:
            data = json_object(request)

            record = save_validated(Examination(
                exam_name=data['name'],
                course_name=data['course'],
                exam_date=data['date'],
                status=data['status']
            ))

            return JsonResponse({
                'message': 'Examination added successfully',
                'id': record.examination_id
            }, status=201)

        except ValidationError:
            return JsonResponse({"error": "Invalid examination data."}, status=400)
        except (json.JSONDecodeError, KeyError, TypeError, ValueError):
            return JsonResponse({"error": "Invalid examination data."}, status=400)


@api_view("PUT", "admin", "teacher")
def update_examination(request, examination_id):
    if request.method == 'PUT':
        try:
            data = json_object(request)

            record = Examination.objects.get(
                examination_id=examination_id
            )

            record.exam_name = data['name']
            record.course_name = data['course']
            record.exam_date = data['date']
            record.status = data['status']
            save_validated(record)

            return JsonResponse({
                'message': 'Examination updated successfully'
            })

        except Examination.DoesNotExist:
            return JsonResponse({'error': 'Examination not found'}, status=404)

        except ValidationError:
            return JsonResponse({"error": "Invalid examination data."}, status=400)
        except (json.JSONDecodeError, KeyError, TypeError, ValueError):
            return JsonResponse({"error": "Invalid examination data."}, status=400)


@api_view("DELETE", "admin", "teacher")
def delete_examination(request, examination_id):
    if request.method == 'DELETE':
        try:
            record = Examination.objects.get(
                examination_id=examination_id
            )
            record.delete()

            return JsonResponse({
                'message': 'Examination deleted successfully'
            })

        except Examination.DoesNotExist:
            return JsonResponse({'error': 'Examination not found'}, status=404)
