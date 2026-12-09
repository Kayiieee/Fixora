from django import forms

from accounts.models import Role, User
from facilities.models import Building, Category

from .models import Priority
from .reporting import ReportScope


class TechnicianChoiceField(forms.ModelChoiceField):
    def label_from_instance(self, technician):
        return technician.get_full_name() or technician.display_name or technician.username


class DispatchForm(forms.Form):
    action = forms.ChoiceField(
        choices=[("review", "Review"), ("priority", "Priority"), ("assign", "Assign"), ("close", "Close")],
        error_messages={"required": "Select a request action.", "invalid_choice": "Select a valid request action."},
    )
    revision = forms.DateTimeField(
        error_messages={
            "required": "Reload the request before submitting an action.",
            "invalid": "Reload the request before submitting an action.",
        },
    )
    priority = forms.ChoiceField(
        choices=Priority.choices,
        required=False,
        error_messages={"required": "Select a priority.", "invalid_choice": "Select a valid priority."},
        widget=forms.Select(attrs={"class": "control w-full"}),
    )
    technician = TechnicianChoiceField(
        queryset=User.objects.filter(role=Role.TECHNICIAN, is_active=True).order_by("username"),
        required=False,
        empty_label="Select a technician",
        error_messages={
            "required": "Select an active technician.",
            "invalid_choice": "Select an active technician.",
            "invalid_pk_value": "Select an active technician.",
        },
        widget=forms.Select(attrs={"class": "control w-full", "required": True}),
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.is_bound:
            action = self.data.get("action")
            if action == "priority":
                self.fields["priority"].required = True
            elif action == "assign":
                self.fields["technician"].required = True


class ReportFiltersForm(forms.Form):
    date_from = forms.DateField(
        label="From date", required=False, input_formats=["%Y-%m-%d"],
        widget=forms.DateInput(format="%Y-%m-%d", attrs={"type": "date", "class": "control w-full"}),
    )
    date_to = forms.DateField(
        label="Through date", required=False, input_formats=["%Y-%m-%d"],
        widget=forms.DateInput(format="%Y-%m-%d", attrs={"type": "date", "class": "control w-full"}),
    )
    building = forms.ModelChoiceField(
        queryset=Building.objects.order_by("code"), to_field_name="code", required=False,
        empty_label="All buildings", widget=forms.Select(attrs={"class": "control w-full"}),
    )
    category = forms.ModelChoiceField(
        queryset=Category.objects.order_by("code"), to_field_name="code", required=False,
        empty_label="All categories", widget=forms.Select(attrs={"class": "control w-full"}),
    )
    technician = forms.ModelChoiceField(
        queryset=User.objects.filter(role=Role.TECHNICIAN), required=False,
        widget=forms.HiddenInput,
    )

    def clean(self):
        fields = super().clean()
        first, last = fields.get("date_from"), fields.get("date_to")
        if first and last and last < first:
            self.add_error("date_to", "Enter a through date on or after the from date.")
        return fields

    def report_scope(self):
        return ReportScope(**{
            name: self.cleaned_data[name] for name in ("date_from", "date_to", "building", "category")
        })
