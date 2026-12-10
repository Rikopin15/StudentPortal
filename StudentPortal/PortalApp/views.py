from django.contrib import messages
from django.db import transaction
from django.db.models import Count, Q
from django.shortcuts import redirect, render

from .models import Student, Subject, Enrollment, EnrollmentRequest, AdvisedSubject

DROP_REASONS = ["Schedule conflict", "Financial reasons"]
ADD_REASONS = ["Needed for my curriculum", "Replacing a dropped subject"]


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

    schedule = (
        Enrollment.objects
        .filter(student=student, status="enrolled")
        .select_related("subject")
        .order_by("subject__code")
    )
    advised = (
        AdvisedSubject.objects
        .filter(student=student)
        .select_related("subject")
        .order_by("subject__code")
    )
    return render(request, "home.html", {
        "student": student,
        "schedule": schedule,
        "advised": advised,
    })


def enrollment(request):
    student = get_logged_in_student(request)
    if student is None:
        return redirect("login")

    if request.method == "POST":
        create_requests(request, student)
        return redirect("enrollment")  # redirect after POST so refresh doesn't resubmit

    # Show each office decision (approved / rejected) to the student once.
    decided = list(
        EnrollmentRequest.objects
        .filter(student=student, seen_by_student=False)
        .exclude(status="pending")
        .select_related("subject")
    )
    for req in decided:
        kind = req.get_request_type_display().lower()
        if req.status == "approved":
            text = f"Your request to {kind} {req.subject.code} was approved."
            if req.office_remarks:
                text += f" Note from the office: {req.office_remarks}"
            messages.success(request, text)
        else:
            text = f"Your request to {kind} {req.subject.code} was rejected."
            if req.office_remarks:
                text += f" Reason: {req.office_remarks}"
            messages.error(request, text)
    EnrollmentRequest.objects.filter(pk__in=[r.pk for r in decided]).update(seen_by_student=True)

    schedule = list(
        Enrollment.objects
        .filter(student=student, status="enrolled")
        .select_related("subject")
        .order_by("subject__code")
    )
    enrolled_ids = [e.subject_id for e in schedule]

    pending_ids = set(
        EnrollmentRequest.objects
        .filter(student=student, status="pending")
        .values_list("subject_id", flat=True)
    )

    # Subjects that already have a pending ticket can't be requested again.
    droppable = [e for e in schedule if e.subject_id not in pending_ids]

    available = list(
        Subject.objects
        .exclude(pk__in=enrolled_ids)
        .exclude(pk__in=pending_ids)
        .annotate(taken=Count("enrollments", filter=Q(enrollments__status="enrolled")))
    )
    for subject in available:
        subject.slots_left = subject.capacity - subject.taken

    # Only tickets still waiting for the office are shown.
    ticket_list = (
        EnrollmentRequest.objects
        .filter(student=student, status="pending")
        .select_related("subject")
        .order_by("date_requested")
    )

    return render(request, "enrollment.html", {
        "student": student,
        "schedule": schedule,
        "droppable": droppable,
        "available": available,
        "ticket_list": ticket_list,
        "drop_reasons": DROP_REASONS,
        "add_reasons": ADD_REASONS,
        "sent": request.session.pop("request_sent", None),
    })


def create_requests(request, student):
    action = request.POST.get("action")
    if action not in ("add", "drop"):
        return

    ids = request.POST.getlist("subject_ids") + request.POST.getlist("subject_id")
    ids = [i for i in ids if i.isdigit()]
    if not ids:
        messages.error(request, "Please select at least one subject.")
        return

    reason = request.POST.get("reason", "")
    other_text = request.POST.get("other_text", "").strip()
    valid_reasons = DROP_REASONS if action == "drop" else ADD_REASONS

    if reason == "other":
        if not other_text:
            messages.error(request, "Please specify your reason.")
            return
        reason_text = f"Others: {other_text[:200]}"
    elif reason in valid_reasons:
        reason_text = reason
    else:
        messages.error(request, "Please select a reason.")
        return

    created = 0
    with transaction.atomic():
        for subject in Subject.objects.filter(pk__in=ids):
            is_enrolled = Enrollment.objects.filter(
                student=student, subject=subject, status="enrolled").exists()
            has_pending = EnrollmentRequest.objects.filter(
                student=student, subject=subject, status="pending").exists()

            if has_pending:
                messages.error(request, f"{subject.code} already has a pending request.")
                continue
            if action == "add":
                if is_enrolled:
                    messages.error(request, f"You are already enrolled in {subject.code}.")
                    continue
                taken = Enrollment.objects.filter(subject=subject, status="enrolled").count()
                if taken >= subject.capacity:
                    messages.error(request, f"{subject.code} is full.")
                    continue
            elif not is_enrolled:
                messages.error(request, f"You are not enrolled in {subject.code}.")
                continue

            EnrollmentRequest.objects.create(
                student=student, subject=subject,
                request_type=action, reason=reason_text,
            )
            created += 1

    if created:
        request.session["request_sent"] = "DROPPING" if action == "drop" else "ADDING"