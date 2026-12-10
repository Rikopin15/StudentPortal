from django import forms
from django.contrib import admin, messages

from .models import Student, Subject, Enrollment, EnrollmentRequest, TodoItem

from .models import Student, Subject, Enrollment, EnrollmentRequest, AdvisedSubject, TodoItem


class AdvisedInline(admin.TabularInline):
    model = AdvisedSubject
    extra = 1

class StudentAdminForm(forms.ModelForm):
    new_password = forms.CharField(
        required=False,
        widget=forms.PasswordInput(render_value=False),
        help_text="Type a password here. It is saved hashed. Leave blank to keep the current one.",
    )

    class Meta:
        model = Student
        exclude = ["password"]


@admin.register(Student)
class StudentAdmin(admin.ModelAdmin):
    form = StudentAdminForm
    list_display = ["student_number", "full_name", "email", "is_enrolled"]
    search_fields = ["student_number", "full_name", "email"]

    def save_model(self, request, obj, form, change):
        if form.cleaned_data.get("new_password"):
            obj.set_password(form.cleaned_data["new_password"])
        super().save_model(request, obj, form, change)


@admin.register(Subject)
class SubjectAdmin(admin.ModelAdmin):
    list_display = ["code", "title", "units", "modality", "cycle", "time", "days", "room", "capacity"]
    search_fields = ["code", "title"]


@admin.register(Enrollment)
class EnrollmentAdmin(admin.ModelAdmin):
    list_display = ["student", "subject", "status", "date_added", "date_dropped"]
    list_filter = ["status"]


@admin.register(EnrollmentRequest)
class EnrollmentRequestAdmin(admin.ModelAdmin):
    list_display = ["student", "request_type", "subject", "reason", "status", "date_requested"]
    list_filter = ["status", "request_type"]
    search_fields = ["student__student_number", "student__full_name", "subject__code"]
    fields = ["student", "subject", "request_type", "reason", "date_requested",
              "status", "office_remarks", "date_processed"]
    actions = ["approve_requests", "reject_requests"]

    def get_readonly_fields(self, request, obj=None):
        fixed = ["student", "subject", "request_type", "reason", "date_requested", "date_processed"]
        if obj and obj.status != "pending":
            return fixed + ["status", "office_remarks"]  # decided tickets are locked
        return fixed

    def has_add_permission(self, request):
        return False  # tickets come from students only

    def save_model(self, request, obj, form, change):
        # Changing Status on the ticket page goes through approve()/reject(),
        # so the student's enrollment is updated and the remarks are kept.
        if change and "status" in form.changed_data:
            new_status = obj.status
            obj.status = "pending"
            try:
                if new_status == "approved":
                    obj.approve(remarks=obj.office_remarks)
                elif new_status == "rejected":
                    obj.reject(remarks=obj.office_remarks)
                else:
                    obj.status = new_status
                    obj.save()
            except ValueError as e:
                self.message_user(request, f"Not applied: {e}", level=messages.ERROR)
            return
        super().save_model(request, obj, form, change)

    @admin.action(description="Approve selected requests")
    def approve_requests(self, request, queryset):
        done = 0
        for req in queryset.filter(status="pending"):
            try:
                req.approve()
                done += 1
            except ValueError as e:
                self.message_user(request, f"{req}: {e}", level=messages.ERROR)
        if done:
            self.message_user(request, f"{done} request(s) approved.", level=messages.SUCCESS)

    @admin.action(description="Reject selected requests")
    def reject_requests(self, request, queryset):
        done = 0
        for req in queryset.filter(status="pending"):
            req.reject()
            done += 1
        if done:
            self.message_user(request, f"{done} request(s) rejected.", level=messages.SUCCESS)


admin.site.register(TodoItem)