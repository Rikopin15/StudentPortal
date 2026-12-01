from django.shortcuts import render
from .models import Student, Subject, Enrollment


def home(request):
    return render(request, "home.html")