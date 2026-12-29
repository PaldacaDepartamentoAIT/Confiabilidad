from typing import Any

from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError, CommandParser
from django.utils.translation import gettext as _

from apps.accounts.management.console import format_validation_error
from apps.accounts.models import User
from apps.companies.invitations import (
    InvitationError,
    accept_invitation,
    check_invitation,
    create_invitation,
)
from apps.companies.models import Company
from apps.companies.services import create_company, get_company_detail, list_companies


class Command(BaseCommand):
    help = "Create, list, show, or delete companies from the console."

    def add_arguments(self, parser: CommandParser) -> None:
        actions = parser.add_subparsers(dest="action", required=True)

        create_parser = actions.add_parser("create", help="Create a company.")
        create_parser.add_argument("--email", required=True)
        create_parser.add_argument("--name", required=True)
        create_parser.add_argument("--description", default="")

        list_parser = actions.add_parser("list", help="List companies, optionally by owner.")
        list_parser.add_argument("--email", default="")

        show_parser = actions.add_parser("show", help="Show a company and its members.")
        show_parser.add_argument("--id", type=int, required=True)

        delete_parser = actions.add_parser("delete", help="Delete a company.")
        delete_parser.add_argument("--id", type=int, required=True)

        invite_parser = actions.add_parser("invite", help="Create a company invitation.")
        invite_parser.add_argument("--company-id", type=int, required=True)
        invite_parser.add_argument("--owner", required=True)
        invite_parser.add_argument("--email", required=True)
        invite_parser.add_argument("--locale", default="es")

        check_parser = actions.add_parser("check-invite", help="Validate an invitation token.")
        check_parser.add_argument("--token", required=True)

        accept_parser = actions.add_parser("accept-invite", help="Accept a company invitation.")
        accept_parser.add_argument("--token", required=True)
        accept_parser.add_argument("--email", required=True)

    def handle(self, *args: Any, **options: Any) -> None:
        action = str(options["action"]).replace("-", "_")
        getattr(self, f"_{action}")(options)

    def _create(self, options: dict[str, Any]) -> None:
        email = str(options["email"]).strip()
        owner = User.active.filter(email__iexact=email).first()
        if owner is None:
            raise CommandError(_("Unknown or inactive account: %(email)s") % {"email": email})
        try:
            company = create_company(
                owner,
                name=str(options["name"]),
                description=str(options["description"]),
            )
        except ValidationError as error:
            raise CommandError(format_validation_error(error)) from error
        self.stdout.write(f"id={company.pk} name={company.name} owner={owner.email}")

    def _list(self, options: dict[str, Any]) -> None:
        email = str(options["email"]).strip()
        if email:
            user = User.objects.filter(email__iexact=email).first()
            items = list_companies(user) if user is not None else []
            lines = [f"id={i.company.pk} name={i.company.name} role={i.role}" for i in items]
        else:
            queryset = Company.objects.select_related("owner").order_by("id")
            lines = [f"id={c.pk} name={c.name} owner={c.owner.email}" for c in queryset]
        if not lines:
            self.stdout.write("none")
            return
        for line in lines:
            self.stdout.write(line)

    def _show(self, options: dict[str, Any]) -> None:
        company_id = int(options["id"])
        company = Company.objects.select_related("owner").filter(pk=company_id).first()
        if company is None:
            raise CommandError(_("Unknown company id: %(id)s") % {"id": company_id})
        detail = get_company_detail(company.owner, company.pk)
        assert detail is not None
        self.stdout.write(f"id={company.pk} name={company.name}")
        self.stdout.write(f"description: {company.description or 'none'}")
        self.stdout.write("members:")
        for member in detail.members:
            self.stdout.write(f"  {member.user.email} role={member.role}")

    def _delete(self, options: dict[str, Any]) -> None:
        company_id = int(options["id"])
        deleted, _details = Company.objects.filter(pk=company_id).delete()
        if not deleted:
            raise CommandError(_("Unknown company id: %(id)s") % {"id": company_id})
        self.stdout.write(f"deleted={company_id}")

    def _invite(self, options: dict[str, Any]) -> None:
        owner_email = str(options["owner"]).strip()
        owner = User.active.filter(email__iexact=owner_email).first()
        if owner is None:
            raise CommandError(_("Unknown or inactive account: %(email)s") % {"email": owner_email})
        try:
            created = create_invitation(
                owner,
                int(options["company_id"]),
                email=str(options["email"]),
                locale=str(options["locale"]),
            )
        except ValidationError as error:
            raise CommandError(format_validation_error(error)) from error
        except InvitationError as error:
            raise CommandError(str(error)) from error
        self.stdout.write(
            f"id={created.invitation.pk} company_id={created.invitation.company_id} "
            f"email={created.invitation.email} token={created.raw_token}"
        )

    def _check_invite(self, options: dict[str, Any]) -> None:
        try:
            checked = check_invitation(str(options["token"]))
        except InvitationError as error:
            raise CommandError(str(error)) from error
        self.stdout.write(f"valid=true company_id={checked.company_id}")

    def _accept_invite(self, options: dict[str, Any]) -> None:
        email = str(options["email"]).strip()
        user = User.active.filter(email__iexact=email).first()
        if user is None:
            raise CommandError(_("Unknown or inactive account: %(email)s") % {"email": email})
        try:
            accepted = accept_invitation(user, str(options["token"]))
        except InvitationError as error:
            raise CommandError(str(error)) from error
        already = "true" if accepted.already_member else "false"
        self.stdout.write(
            f"company_id={accepted.company.pk} role={accepted.membership.role} "
            f"already_member={already}"
        )
