from django.shortcuts import render, redirect
from .models import Student, Subject, Enrollment


def home(request):
    return render(request, "home.html")


def login(request):
    if request.method == "POST":
        student_id = request.POST.get("studentId")
        password = request.POST.get("password")

        if student_id == "Useradmin" and password == "admin":
            return redirect("home")

        return render(request, "login.html", {
            "error": "Invalid Student ID or Password."
        })

    return render(request, "login.html")


def enrollment(request):
    subjects = Subject.objects.all()
    enrollments = Enrollment.objects.filter(status="enrolled")

    return render(request, "enrollment.html", {
        "subjects": subjects,
        "enrollments": enrollments,
    })

def logout(request):
    request.session.flush()
    return redirect("login")