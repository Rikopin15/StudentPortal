from django.db import models, transaction
from django.db.models.signals import post_save
from django.dispatch import receiver
from django.contrib.auth.hashers import make_password, check_password
from django.utils import timezone


class Student(models.Model):
    full_name = models.CharField(max_length=100)
    email = models.EmailField(unique=True)
    student_number = models.CharField(max_length=9, unique=True)
    is_enrolled = models.BooleanField(default=False)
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
    MODALITY_CHOICES = [
        ("Face-to-face", "Face-to-face"),
        ("Online", "Online"),
        ("Hybrid", "Hybrid"),
    ]

    code = models.CharField(max_length=15, unique=True)   # CLASS CODE, e.g. NTC-IT-002
    title = models.CharField(max_length=150)              # SUBJECT
    units = models.PositiveSmallIntegerField(default=3)
    capacity = models.PositiveIntegerField(default=40)    # max students per section
    modality = models.CharField(max_length=20, choices=MODALITY_CHOICES, default="Face-to-face")
    cycle = models.CharField(max_length=20, blank=True, default="")   # e.g. 1st Cycle
    time = models.CharField(max_length=30, blank=True, default="")    # e.g. 8:00-9:30 AM
    days = models.CharField(max_length=20, blank=True, default="")    # e.g. MWF
    room = models.CharField(max_length=20, blank=True, default="")    # e.g. Rm 301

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


class AdvisedSubject(models.Model):
    """Subjects the school recommends for a student (shown under Advised Subjects)."""
    student = models.ForeignKey(Student, on_delete=models.CASCADE, related_name="advised")
    subject = models.ForeignKey(Subject, on_delete=models.CASCADE, related_name="advised_to")

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["student", "subject"], name="unique_advised_subject")
        ]

    def __str__(self):
        return f"{self.student} - {self.subject.code}"


class EnrollmentRequest(models.Model):
    """A ticket sent by a student. It changes nothing until the office approves it."""

    TYPE_CHOICES = [
        ("add", "Add"),
        ("drop", "Drop"),
    ]
    STATUS_CHOICES = [
        ("pending", "Pending"),
        ("approved", "Approved"),
        ("rejected", "Rejected"),
    ]

    student = models.ForeignKey(Student, on_delete=models.CASCADE, related_name="requests")
    subject = models.ForeignKey(Subject, on_delete=models.PROTECT, related_name="requests")
    request_type = models.CharField(max_length=4, choices=TYPE_CHOICES)
    reason = models.CharField(max_length=255)
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default="pending")
    office_remarks = models.CharField(max_length=255, blank=True, default="")
    date_requested = models.DateTimeField(auto_now_add=True)
    date_processed = models.DateTimeField(null=True, blank=True)
    seen_by_student = models.BooleanField(default=False)  # True once the student has been shown the decision

    class Meta:
        ordering = ["-date_requested"]

    def __str__(self):
        return f"{self.student} - {self.get_request_type_display()} {self.subject.code} ({self.status})"

    def approve(self, remarks=None):
        """Apply the request to the student's enrollments."""
        if self.status != "pending":
            raise ValueError("This request was already processed.")

        with transaction.atomic():
            existing = Enrollment.objects.filter(student=self.student, subject=self.subject).first()

            if self.request_type == "add":
                if existing and existing.status == "enrolled":
                    raise ValueError("Student is already enrolled in this subject.")
                taken = Enrollment.objects.filter(subject=self.subject, status="enrolled").count()
                if taken >= self.subject.capacity:
                    raise ValueError(f"{self.subject.code} is full.")
                if existing:
                    existing.status = "enrolled"
                    existing.date_dropped = None
                    existing.save()
                else:
                    Enrollment.objects.create(student=self.student, subject=self.subject)
            else:
                if not existing or existing.status != "enrolled":
                    raise ValueError("Student is not enrolled in this subject.")
                existing.status = "dropped"
                existing.date_dropped = timezone.now()
                existing.save()

            self.status = "approved"
            self.date_processed = timezone.now()
            if remarks is not None:
                self.office_remarks = remarks
            self.save()

    def reject(self, remarks=None):
        if self.status != "pending":
            raise ValueError("This request was already processed.")
        self.status = "rejected"
        self.date_processed = timezone.now()
        if remarks is not None:
            self.office_remarks = remarks
        self.save()


class TodoItem(models.Model):
    title = models.CharField(max_length=200)
    completed = models.BooleanField(default=False)

    def __str__(self):
        return self.title


# ---------- Automatic advised subjects ----------

@receiver(post_save, sender=Student)
def advise_subjects_to_new_student(sender, instance, created, **kwargs):
    """When a student is created, advise every existing subject to them."""
    if created:
        AdvisedSubject.objects.bulk_create(
            [AdvisedSubject(student=instance, subject=s) for s in Subject.objects.all()],
            ignore_conflicts=True,
        )


@receiver(post_save, sender=Subject)
def advise_new_subject_to_students(sender, instance, created, **kwargs):
    """When a subject is created, advise it to every existing student."""
    if created:
        AdvisedSubject.objects.bulk_create(
            [AdvisedSubject(student=s, subject=instance) for s in Student.objects.all()],
            ignore_conflicts=True,
        )