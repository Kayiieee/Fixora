from django import forms

from accounts.models import Role, User

from .models import Priority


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
