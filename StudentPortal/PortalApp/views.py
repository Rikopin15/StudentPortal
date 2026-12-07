from django.contrib import messages
from django.db import transaction
from django.db.models import Count, Q, Sum
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from .models import Student, Subject, Enrollment


def login(request):
    if request.method == "POST":
        student_id = request.POST.get("studentId", "").strip()
        password = request.POST.get("password", "")

        try:
            student = Student.objects.get(student_number=student_id)
        except Student.DoesNotExist:
            student = None

        if student and student.check_password(password):
            request.session["student_id"] = student.id
            return redirect("home")

        return render(request, "login.html", {"error": "Invalid Student ID or Password."})

    return render(request, "login.html")


def logout(request):
    request.session.flush()
    return redirect("login")


def get_logged_in_student(request):
    student_pk = request.session.get("student_id")
    if student_pk is None:
        return None
    return Student.objects.filter(pk=student_pk).first()


def home(request):
    student = get_logged_in_student(request)
    if student is None:
        return redirect("login")
    return render(request, "home.html", {"student": student})


def enrollment(request):
    student = get_logged_in_student(request)
    if student is None:
        return redirect("login")

    if request.method == "POST":
        action = request.POST.get("action")

        if action == "add":
            add_subject(request, student)
        elif action == "drop":
            drop_subject(request, student)

        return redirect("enrollment")

    enrolled = (
        Enrollment.objects
        .filter(student=student, status="enrolled")
        .select_related("subject")
    )
    enrolled_ids = enrolled.values_list("subject_id", flat=True)

    available = (
        Subject.objects
        .exclude(pk__in=enrolled_ids)
        .annotate(taken=Count("enrollments", filter=Q(enrollments__status="enrolled")))
    )
    for subject in available:
        subject.slots_left = subject.capacity - subject.taken

    total_units = enrolled.aggregate(total=Sum("subject__units"))["total"] or 0

    return render(request, "enrollment.html", {
        "student": student,
        "enrolled": enrolled,
        "available": available,
        "total_units": total_units,
    })


def add_subject(request, student):
    subject = get_object_or_404(Subject, pk=request.POST.get("subject_id"))

    with transaction.atomic():
        existing = Enrollment.objects.filter(student=student, subject=subject).first()

        if existing and existing.status == "enrolled":
            messages.error(request, f"You are already enrolled in {subject.code}.")
            return

        taken = Enrollment.objects.filter(subject=subject, status="enrolled").count()
        if taken >= subject.capacity:
            messages.error(request, f"{subject.code} is full.")
            return

        if existing:
            existing.status = "enrolled"
            existing.date_dropped = None
            existing.save()
        else:
            Enrollment.objects.create(student=student, subject=subject)

    messages.success(request, f"Added {subject.code} - {subject.title}.")


def drop_subject(request, student):
    enrollment = get_object_or_404(
        Enrollment, pk=request.POST.get("enrollment_id"),
        student=student, status="enrolled",
    )
    enrollment.status = "dropped"
    enrollment.date_dropped = timezone.now()
    enrollment.save()

    messages.success(request, f"Dropped {enrollment.subject.code}.")