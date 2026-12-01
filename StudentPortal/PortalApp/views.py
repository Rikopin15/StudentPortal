from django.shortcuts import render
from .models import Student, Subject, Enrollment


def home(request):
    return render(request, "home.html")


def login(request):
    return render(request, "login.html")


def enrollment(request):
    subjects = Subject.objects.all()
    enrollments = Enrollment.objects.filter(status="enrolled")
    return render(request, "enrollment.html", {
        "subjects": subjects,
        "enrollments": enrollments,
    })