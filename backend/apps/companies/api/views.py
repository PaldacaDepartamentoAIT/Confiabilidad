from typing import Any, ClassVar

from django.utils.decorators import method_decorator
from django.views.decorators.csrf import ensure_csrf_cookie
from rest_framework import status
from rest_framework.parsers import JSONParser
from rest_framework.permissions import AllowAny
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.api.auth_views import _body_language, _BrowserCsrfMixin, _require_auth
from apps.accounts.api.language import request_language
from apps.accounts.api.views import _read_body, _unreadable
from apps.companies.api import messages
from apps.companies.api.serializers import (
    serialize_company_detail,
    serialize_company_summary,
    validate_company_create_payload,
    validate_invitation_create_payload,
    validate_invitation_token_payload,
)
from apps.companies.invitations import (
    AlreadyMemberError,
    CompanyNotFoundError,
    InvitationEmailMismatchError,
    InvitationInvalidError,
    NotCompanyOwnerError,
    accept_invitation,
    check_invitation,
    create_invitation,
)
from apps.companies.services import create_company, get_company_detail, list_companies
from apps.companies.throttling import check_invite_ip


class AppCompaniesView(APIView):
    authentication_classes: list[Any] = []
    permission_classes = [AllowAny]
    parser_classes = [JSONParser]
    client_kind: ClassVar[str] = "app"

    def get(self, request: Request) -> Response:
        language = request_language(
            request.query_params.get("language"), request.headers.get("Accept-Language")
        )
        auth = _require_auth(request, self.client_kind, language, require_terms=True)
        if isinstance(auth, Response):
            return auth
        user, _ = auth
        items = [serialize_company_summary(item) for item in list_companies(user)]
        return Response({"companies": items}, status=status.HTTP_200_OK)

    def post(self, request: Request) -> Response:
        body, readable = _read_body(request)
        language = _body_language(request, body, readable)
        auth = _require_auth(request, self.client_kind, language, require_terms=True)
        if isinstance(auth, Response):
            return auth
        if not readable:
            return _unreadable(language)
        user, _ = auth
        validated = validate_company_create_payload(body, language)
        if isinstance(validated, dict):
            return Response({"errors": validated}, status=status.HTTP_400_BAD_REQUEST)
        name, description = validated
        company = create_company(user, name=name, description=description)
        detail = get_company_detail(user, company.pk)
        assert detail is not None
        return Response(serialize_company_detail(detail), status=status.HTTP_201_CREATED)


@method_decorator(ensure_csrf_cookie, name="get")
class BrowserCompaniesView(_BrowserCsrfMixin, AppCompaniesView):
    pass


class AppCompanyDetailView(APIView):
    authentication_classes: list[Any] = []
    permission_classes = [AllowAny]
    parser_classes = [JSONParser]
    client_kind: ClassVar[str] = "app"

    def get(self, request: Request, company_id: int) -> Response:
        language = request_language(
            request.query_params.get("language"), request.headers.get("Accept-Language")
        )
        auth = _require_auth(request, self.client_kind, language, require_terms=True)
        if isinstance(auth, Response):
            return auth
        user, _ = auth
        detail = get_company_detail(user, company_id)
        if detail is None:
            return Response(status=status.HTTP_404_NOT_FOUND)
        return Response(serialize_company_detail(detail), status=status.HTTP_200_OK)


@method_decorator(ensure_csrf_cookie, name="get")
class BrowserCompanyDetailView(_BrowserCsrfMixin, AppCompanyDetailView):
    pass


class AppCompanyInvitationsView(APIView):
    authentication_classes: list[Any] = []
    permission_classes = [AllowAny]
    parser_classes = [JSONParser]
    client_kind: ClassVar[str] = "app"

    def post(self, request: Request, company_id: int) -> Response:
        body, readable = _read_body(request)
        language = _body_language(request, body, readable)
        auth = _require_auth(request, self.client_kind, language, require_terms=True)
        if isinstance(auth, Response):
            return auth
        verdict = check_invite_ip(str(request.META.get("REMOTE_ADDR", "")))
        if not verdict.allowed:
            return Response(
                {
                    "message": messages.rate_limited_text(language, seconds=verdict.retry_after),
                    "retry_after": verdict.retry_after,
                },
                status=status.HTTP_429_TOO_MANY_REQUESTS,
                headers={"Retry-After": str(verdict.retry_after)},
            )
        if not readable:
            return _unreadable(language)
        user, _ = auth
        validated = validate_invitation_create_payload(body, language)
        if isinstance(validated, dict):
            return Response({"errors": validated}, status=status.HTTP_400_BAD_REQUEST)
        try:
            create_invitation(user, company_id, email=validated, locale=language)
        except CompanyNotFoundError:
            return Response(status=status.HTTP_404_NOT_FOUND)
        except NotCompanyOwnerError as error:
            return Response(
                {"code": error.code, "message": messages.error_text(error.code, language)},
                status=status.HTTP_403_FORBIDDEN,
            )
        except AlreadyMemberError as error:
            return Response(
                {
                    "errors": {
                        "email": [
                            {
                                "code": error.code,
                                "message": messages.error_text(error.code, language),
                            }
                        ]
                    }
                },
                status=status.HTTP_400_BAD_REQUEST,
            )
        return Response(
            {"message": messages.invitation_sent_text(language)},
            status=status.HTTP_201_CREATED,
        )


class BrowserCompanyInvitationsView(_BrowserCsrfMixin, AppCompanyInvitationsView):
    pass


def _parse_token_request(request: Request) -> tuple[str, str] | Response:
    body, readable = _read_body(request)
    language = _body_language(request, body, readable)
    if not readable:
        return _unreadable(language)
    validated = validate_invitation_token_payload(body, language)
    if isinstance(validated, dict):
        return Response({"errors": validated}, status=status.HTTP_400_BAD_REQUEST)
    return validated, language


class AppCompanyInvitationCheckView(APIView):
    authentication_classes: list[Any] = []
    permission_classes = [AllowAny]
    parser_classes = [JSONParser]

    def post(self, request: Request) -> Response:
        parsed = _parse_token_request(request)
        if isinstance(parsed, Response):
            return parsed
        token, language = parsed
        try:
            check_invitation(token)
        except InvitationInvalidError as error:
            return Response(
                {"code": error.code, "message": messages.error_text(error.code, language)},
                status=status.HTTP_404_NOT_FOUND,
            )
        return Response({"valid": True}, status=status.HTTP_200_OK)


class BrowserCompanyInvitationCheckView(_BrowserCsrfMixin, AppCompanyInvitationCheckView):
    pass


class AppCompanyInvitationAcceptView(APIView):
    authentication_classes: list[Any] = []
    permission_classes = [AllowAny]
    parser_classes = [JSONParser]
    client_kind: ClassVar[str] = "app"

    def post(self, request: Request) -> Response:
        body, readable = _read_body(request)
        language = _body_language(request, body, readable)
        auth = _require_auth(request, self.client_kind, language, require_terms=True)
        if isinstance(auth, Response):
            return auth
        if not readable:
            return _unreadable(language)
        validated = validate_invitation_token_payload(body, language)
        if isinstance(validated, dict):
            return Response({"errors": validated}, status=status.HTTP_400_BAD_REQUEST)
        user, _ = auth
        try:
            accepted = accept_invitation(user, validated)
        except InvitationInvalidError as error:
            return Response(
                {"code": error.code, "message": messages.error_text(error.code, language)},
                status=status.HTTP_404_NOT_FOUND,
            )
        except InvitationEmailMismatchError as error:
            return Response(
                {"code": error.code, "message": messages.error_text(error.code, language)},
                status=status.HTTP_403_FORBIDDEN,
            )
        return Response(
            {
                "company_id": accepted.company.pk,
                "company_name": accepted.company.name,
                "role": accepted.membership.role,
                "already_member": accepted.already_member,
            },
            status=status.HTTP_200_OK,
        )


class BrowserCompanyInvitationAcceptView(_BrowserCsrfMixin, AppCompanyInvitationAcceptView):
    pass
