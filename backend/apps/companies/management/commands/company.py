from typing import Any

from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError, CommandParser
from django.utils.translation import gettext as _

from apps.accounts.management.console import format_validation_error
from apps.accounts.models import User
from apps.companies.models import Company
from apps.companies.services import (
    PropertyInput,
    create_company,
    get_company_detail,
    list_companies,
)


def _parse_property(raw: str) -> PropertyInput:
    parts = raw.split(":", 2)
    if len(parts) != 3:
        raise CommandError(_("Invalid property format. Use name:type:value."))
    name, prop_type, raw_value = parts
    value: Any = raw_value
    if prop_type == "int":
        try:
            value = int(raw_value)
        except ValueError as error:
            raise CommandError(_("Enter a valid integer.")) from error
    elif prop_type == "float":
        try:
            value = float(raw_value)
        except ValueError as error:
            raise CommandError(_("Enter a valid decimal number.")) from error
    return PropertyInput(name=name, type=prop_type, value=value)


class Command(BaseCommand):
    help = "Create, list, show, or delete companies from the console."

    def add_arguments(self, parser: CommandParser) -> None:
        actions = parser.add_subparsers(dest="action", required=True)

        create_parser = actions.add_parser("create", help="Create a preliminary company.")
        create_parser.add_argument("--email", required=True)
        create_parser.add_argument("--name", required=True)
        create_parser.add_argument(
            "--property",
            action="append",
            default=[],
            dest="properties",
            help="Dynamic property in name:type:value format.",
        )

        list_parser = actions.add_parser("list", help="List companies, optionally by owner.")
        list_parser.add_argument("--email", default="")

        show_parser = actions.add_parser("show", help="Show a company and its members.")
        show_parser.add_argument("--id", type=int, required=True)

        delete_parser = actions.add_parser("delete", help="Delete a preliminary company.")
        delete_parser.add_argument("--id", type=int, required=True)

    def handle(self, *args: Any, **options: Any) -> None:
        action = str(options["action"])
        getattr(self, f"_{action}")(options)

    def _create(self, options: dict[str, Any]) -> None:
        email = str(options["email"]).strip()
        owner = User.active.filter(email__iexact=email).first()
        if owner is None:
            raise CommandError(_("Unknown or inactive account: %(email)s") % {"email": email})
        properties = [_parse_property(str(item)) for item in options["properties"]]
        try:
            company = create_company(owner, name=str(options["name"]), properties=properties)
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
        self.stdout.write("properties:")
        if not detail.properties:
            self.stdout.write("  none")
        else:
            for prop in detail.properties:
                self.stdout.write(f"  {prop.name} ({prop.type})={prop.value}")
        self.stdout.write("members:")
        for member in detail.members:
            self.stdout.write(f"  {member.user.email} role={member.role}")

    def _delete(self, options: dict[str, Any]) -> None:
        company_id = int(options["id"])
        deleted, _details = Company.objects.filter(pk=company_id).delete()
        if not deleted:
            raise CommandError(_("Unknown company id: %(id)s") % {"id": company_id})
        self.stdout.write(f"deleted={company_id}")
