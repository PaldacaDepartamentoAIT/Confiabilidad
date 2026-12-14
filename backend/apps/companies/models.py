from typing import Any

from django.conf import settings
from django.db import models
from django.utils.translation import gettext_lazy as _


class Company(models.Model):
    name = models.CharField(max_length=100)
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="owned_companies",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = _("company")
        verbose_name_plural = _("companies")

    def __str__(self) -> str:
        return f"{self.name} ({self.owner})"

    def save(self, *args: Any, **kwargs: Any) -> None:
        self.name = self.name.strip()
        self.full_clean(validate_unique=False)
        super().save(*args, **kwargs)


class CompanyMembership(models.Model):
    class Role(models.TextChoices):
        OWNER = "owner", _("owner")
        ADMIN = "admin", _("admin")
        MEMBER = "member", _("member")

    company = models.ForeignKey(Company, on_delete=models.CASCADE, related_name="memberships")
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="company_memberships",
    )
    role = models.CharField(max_length=10, choices=Role.choices)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = _("company membership")
        verbose_name_plural = _("company memberships")
        constraints = [
            models.UniqueConstraint(fields=["company", "user"], name="unique_company_membership"),
        ]

    def __str__(self) -> str:
        return f"{self.user} @ {self.company_id} ({self.role})"


class CompanyProperty(models.Model):
    class Type(models.TextChoices):
        STRING = "string", _("string")
        INT = "int", _("int")
        FLOAT = "float", _("float")
        EMAIL = "email", _("email")
        LINK = "link", _("link")

    company = models.ForeignKey(Company, on_delete=models.CASCADE, related_name="properties")
    name = models.CharField(max_length=100)
    type = models.CharField(max_length=10, choices=Type.choices)
    value = models.JSONField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = _("company property")
        verbose_name_plural = _("company properties")
        ordering = ["id"]
        constraints = [
            models.UniqueConstraint(fields=["company", "name"], name="unique_company_property"),
        ]

    def __str__(self) -> str:
        return f"{self.company_id}:{self.name} ({self.type})"

    def save(self, *args: Any, **kwargs: Any) -> None:
        self.name = self.name.strip()
        self.full_clean(validate_unique=False)
        super().save(*args, **kwargs)


def owns_company(user: Any) -> bool:
    return Company.objects.filter(owner=user).exists()
