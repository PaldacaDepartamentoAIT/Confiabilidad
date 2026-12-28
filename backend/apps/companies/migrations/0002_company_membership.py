from typing import Any

import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


def create_owner_memberships(apps: Any, schema_editor: Any) -> None:
    company_model = apps.get_model("companies", "Company")
    membership_model = apps.get_model("companies", "CompanyMembership")
    for company in company_model.objects.all().iterator():
        membership_model.objects.get_or_create(
            company_id=company.pk, user_id=company.owner_id, defaults={"role": "owner"}
        )


class Migration(migrations.Migration):

    dependencies = [
        ("companies", "0001_initial"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.AlterField(
            model_name="company",
            name="name",
            field=models.CharField(max_length=100),
        ),
        migrations.CreateModel(
            name="CompanyMembership",
            fields=[
                (
                    "id",
                    models.BigAutoField(
                        auto_created=True, primary_key=True, serialize=False, verbose_name="ID"
                    ),
                ),
                (
                    "role",
                    models.CharField(
                        choices=[("owner", "owner"), ("admin", "admin"), ("member", "member")],
                        max_length=10,
                    ),
                ),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                (
                    "company",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="memberships",
                        to="companies.company",
                    ),
                ),
                (
                    "user",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="company_memberships",
                        to=settings.AUTH_USER_MODEL,
                    ),
                ),
            ],
            options={
                "verbose_name": "company membership",
                "verbose_name_plural": "company memberships",
                "constraints": [
                    models.UniqueConstraint(
                        fields=("company", "user"), name="unique_company_membership"
                    )
                ],
            },
        ),
        migrations.RunPython(create_owner_memberships, migrations.RunPython.noop),
    ]
