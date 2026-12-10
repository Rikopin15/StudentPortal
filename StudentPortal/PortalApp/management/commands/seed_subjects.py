from django.core.management.base import BaseCommand

from PortalApp.models import Student, Subject, Enrollment, AdvisedSubject

SUBJECTS = [
    # code, title, units, modality, cycle, time, days, room
    ("NTC-IT-001", "Introduction to Information Technology", 3, "Face-to-face", "1st Cycle", "8:00-9:30 AM", "MWF", "Rm 301"),
    ("NTC-IT-002", "Introduction to Computer Networking", 3, "Face-to-face", "1st Cycle", "9:30-11:00 AM", "MWF", "Rm 302"),
    ("NTC-IT-003", "Computer Programming 1", 3, "Hybrid", "1st Cycle", "1:00-2:30 PM", "TTh", "Lab 1"),
    ("NTC-IT-004", "Discrete Mathematics", 3, "Online", "1st Cycle", "2:30-4:00 PM", "TTh", "Online"),
    ("NTC-IT-005", "Database Management Systems", 3, "Face-to-face", "2nd Cycle", "8:00-9:30 AM", "TTh", "Lab 2"),
    ("NTC-IT-006", "Web Development Fundamentals", 3, "Hybrid", "2nd Cycle", "10:00-11:30 AM", "MWF", "Lab 3"),
]


class Command(BaseCommand):
    help = "Add the sample subjects, advise them to every student, and optionally enroll one student."

    def add_arguments(self, parser):
        parser.add_argument("--student", help="Student number to enroll in the first 3 subjects (demo data).")

    def handle(self, *args, **options):
        subjects = []
        for code, title, units, modality, cycle, time, days, room in SUBJECTS:
            subject, _ = Subject.objects.update_or_create(
                code=code,
                defaults=dict(title=title, units=units, modality=modality, cycle=cycle,
                              time=time, days=days, room=room),
            )
            subjects.append(subject)
        self.stdout.write(f"{len(subjects)} subjects ready.")

        for student in Student.objects.all():
            for subject in subjects:
                AdvisedSubject.objects.get_or_create(student=student, subject=subject)
        self.stdout.write("Subjects advised to all students.")

        number = options.get("student")
        if number:
            student = Student.objects.get(student_number=number)
            for subject in subjects[:3]:
                Enrollment.objects.get_or_create(student=student, subject=subject)
            self.stdout.write(f"{student} enrolled in {', '.join(s.code for s in subjects[:3])}.")