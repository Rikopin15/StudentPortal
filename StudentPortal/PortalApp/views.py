from django.http import HttpResponse
from .models import Student, Subject, Enrollment


def home(request):
    return HttpResponse("Student Portal")