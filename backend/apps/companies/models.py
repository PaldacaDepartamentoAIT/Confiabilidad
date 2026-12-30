from datetime import datetime, timedelta
from typing import Any, ClassVar

from django.conf import settings
from django.core.validators import MaxLengthValidator
from django.db import models
from django.db.models.functions import Lower
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from apps.core import fingerprints

DESCRIPTION_MAX_LENGTH = 5000
DEFAULT_INVITATION_EXPIRY_DAYS = 7


class Company(models.Model):
    name = models.CharField(max_length=100)
    description = models.TextField(
        blank=True,
        default="",
        validators=[MaxLengthValidator(DESCRIPTION_MAX_LENGTH)],
    )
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
        self.description = self.description.strip()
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


def normalize_invitation_email(email: str) -> str:
    return email.strip().upper().lower()


def invitation_token_hash(raw_token: str) -> str:
    return fingerprints.code_fingerprint("company_invitation", "token", raw_token)


def default_invitation_expiry() -> datetime:
    days = int(getattr(settings, "COMPANY_INVITATION_EXPIRY_DAYS", DEFAULT_INVITATION_EXPIRY_DAYS))
    return timezone.now() + timedelta(days=days)


class CompanyInvitation(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", _("pending")
        ACCEPTED = "accepted", _("accepted")
        REPLACED = "replaced", _("replaced")

    company = models.ForeignKey(Company, on_delete=models.CASCADE, related_name="invitations")
    invited_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="sent_company_invitations",
    )
    email = models.EmailField()
    role = models.CharField(
        max_length=10,
        choices=CompanyMembership.Role.choices,
        default=CompanyMembership.Role.MEMBER,
    )
    token_hash = models.CharField(max_length=64, unique=True)
    locale = models.CharField(max_length=5, default="es")
    status = models.CharField(
        max_length=10,
        choices=Status.choices,
        default=Status.PENDING,
    )
    expires_at = models.DateTimeField(default=default_invitation_expiry)
    accepted_at = models.DateTimeField(null=True, blank=True)
    accepted_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="accepted_company_invitations",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = _("company invitation")
        verbose_name_plural = _("company invitations")
        constraints: ClassVar[list[models.BaseConstraint]] = [
            models.UniqueConstraint(
                models.F("company"),
                Lower("email"),
                condition=models.Q(status="pending"),
                name="unique_pending_company_invitation",
            ),
        ]
        indexes: ClassVar[list[models.Index]] = [
            models.Index(fields=["company", "status"], name="companies_invite_comp_st_idx"),
        ]

    def __str__(self) -> str:
        return f"{self.email} -> {self.company_id} ({self.status})"

    def save(self, *args: Any, **kwargs: Any) -> None:
        self.email = normalize_invitation_email(self.email)
        self.full_clean(validate_unique=False, validate_constraints=False)
        super().save(*args, **kwargs)


def owns_company(user: Any) -> bool:
    return Company.objects.filter(owner=user).exists()
