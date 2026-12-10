from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("maintenance", "0001_initial"),
    ]

    operations = [
        migrations.AddField(
            model_name="servicerequest",
            name="submission_key",
            field=models.UUIDField(blank=True, editable=False, null=True),
        ),
        migrations.AddConstraint(
            model_name="servicerequest",
            constraint=models.UniqueConstraint(
                fields=("requester", "submission_key"), name="request_submission_key_per_requester",
            ),
        ),
        migrations.AddField(
            model_name="maintenanceupdate",
            name="operation_key",
            field=models.UUIDField(blank=True, editable=False, null=True),
        ),
        migrations.AddConstraint(
            model_name="maintenanceupdate",
            constraint=models.UniqueConstraint(
                fields=("assignment", "operation_key"), name="update_operation_key_per_assignment",
            ),
        ),
    ]
