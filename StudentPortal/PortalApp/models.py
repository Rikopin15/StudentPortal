from django.db import models
from django.contrib.auth.hashers import make_password, check_password


class Student(models.Model):
    full_name = models.CharField(max_length=100)
    email = models.EmailField(unique=True)
    student_number = models.CharField(max_length=9, unique=True)
    is_enrolled = models.BooleanField(default=False)  # enrolled in the school/term overall
    password = models.CharField(max_length=128, blank=True)  # stores a hash, not the raw password

    class Meta:
        ordering = ["full_name"]

    def set_password(self, raw_password):
        self.password = make_password(raw_password)

    def check_password(self, raw_password):
        return bool(self.password) and check_password(raw_password, self.password)

    def __str__(self):
        return self.full_name


class Subject(models.Model):
    code = models.CharField(max_length=15, unique=True)   # e.g. NTC_PC13
    title = models.CharField(max_length=150)
    units = models.PositiveSmallIntegerField(default=3)
    capacity = models.PositiveIntegerField(default=40)    # max students per section

    class Meta:
        ordering = ["code"]

    def __str__(self):
        return f"{self.code} - {self.title}"


class Enrollment(models.Model):
    STATUS_CHOICES = [
        ("enrolled", "Enrolled"),
        ("dropped", "Dropped"),
    ]

    student = models.ForeignKey(Student, on_delete=models.CASCADE, related_name="enrollments")
    subject = models.ForeignKey(Subject, on_delete=models.PROTECT, related_name="enrollments")
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default="enrolled")
    date_added = models.DateTimeField(auto_now_add=True)
    date_dropped = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-date_added"]
        constraints = [
            models.UniqueConstraint(fields=["student", "subject"], name="unique_student_subject")
        ]

    def __str__(self):
        return f"{self.student} - {self.subject.code} ({self.status})"


class TodoItem(models.Model):
    title = models.CharField(max_length=200)
    completed = models.BooleanField(default=False)

    def __str__(self):
        return self.title