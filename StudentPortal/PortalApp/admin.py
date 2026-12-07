from django import forms
from django.contrib import admin
from .models import Student, Subject, Enrollment, TodoItem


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


admin.site.register(Subject)
admin.site.register(Enrollment)
admin.site.register(TodoItem)