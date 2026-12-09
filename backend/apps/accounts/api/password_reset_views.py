import dataclasses
from typing import Any

from rest_framework import serializers, status
from rest_framework.parsers import JSONParser
from rest_framework.permissions import AllowAny
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts import password_reset, throttling
from apps.accounts.api import messages
from apps.accounts.api.auth_serializers import _reject_surrogates
from apps.accounts.api.flow_serializers import CompleteSerializer, VerifySerializer
from apps.accounts.api.flow_views import (
    PublicIdSerializer,
    _BrowserMixin,
    _FlowView,
    _not_found,
    _password_params,
    _refused,
)
from apps.accounts.api.language import request_language
from apps.accounts.api.views import (
    _enforce_csrf,
    _known,
    _limited,
    _read_body,
    _render,
    _unreadable,
)


class PasswordResetStartSerializer(serializers.Serializer[dict[str, Any]]):
    email = serializers.EmailField(max_length=254, validators=[_reject_surrogates])
    language = serializers.CharField(
        required=False, allow_null=True, allow_blank=True, default=None
    )

    def validate_email(self, value: str) -> str:
        return value.strip().lower()


class AppPasswordResetStartView(APIView):
    # Sin autenticación: pedir el restablecimiento no depende de ninguna sesión previa.
    authentication_classes: list[Any] = []
    permission_classes = [AllowAny]
    parser_classes = [JSONParser]

    def post(self, request: Request) -> Response:
        header = request.headers.get("Accept-Language")
        body, readable = _read_body(request)
        field = body.get("language") if isinstance(body, dict) else None
        language = request_language(field if isinstance(field, str) else None, header)
        ip = str(request.META.get("REMOTE_ADDR", ""))
        verdict = throttling.check_password_reset_ip(ip, record=False)
        if not verdict.allowed:
            return _limited(verdict, language)
        if not readable:
            throttling.record_password_reset_ip(ip)
            return _unreadable(language)
        serializer = PasswordResetStartSerializer(data=body)
        if not serializer.is_valid():
            throttling.record_password_reset_ip(ip)
            return Response(
                {"errors": _render(serializer.errors, language)},
                status=status.HTTP_400_BAD_REQUEST,
            )
        data = serializer.validated_data
        verdict = throttling.check_password_reset_email_ip(data["email"], ip)
        if not verdict.allowed:
            return _limited(verdict, language)
        throttling.record_password_reset_ip(ip)
        started = password_reset.start(email=data["email"], language=language)
        return Response(
            {
                "public_id": started.public_id,
                "message": messages.password_reset_neutral_text(language),
            },
            status=status.HTTP_202_ACCEPTED,
        )


class BrowserPasswordResetStartView(AppPasswordResetStartView):
    def initial(self, request: Request, *args: Any, **kwargs: Any) -> None:
        _enforce_csrf(request._request)
        super().initial(request, *args, **kwargs)


class _PasswordResetFlowView(_FlowView):
    def check_ip_limit(self, ip: str) -> throttling.Verdict:
        return throttling.check_password_reset_flow_ip(ip)


class AppPasswordResetStatusView(_PasswordResetFlowView):
    serializer_class = PublicIdSerializer
    counts_for_limit = False

    def act(self, data: dict[str, str], language: str) -> Response:
        current = password_reset.status(public_id=data["public_id"])
        if current is None:
            return _not_found(language)
        return Response(dataclasses.asdict(current))


class BrowserPasswordResetStatusView(_BrowserMixin, AppPasswordResetStatusView):
    pass


class AppPasswordResetVerifyView(_PasswordResetFlowView):
    serializer_class = VerifySerializer

    def act(self, data: dict[str, str], language: str) -> Response:
        result = password_reset.verify_code(public_id=data["public_id"], code=data["code"])
        if result is password_reset.VerifyResult.VERIFIED:
            return Response({"result": "verified"})
        return _refused(result.value, language)


class BrowserPasswordResetVerifyView(_BrowserMixin, AppPasswordResetVerifyView):
    pass


class AppPasswordResetResendView(_PasswordResetFlowView):
    serializer_class = PublicIdSerializer

    def act(self, data: dict[str, str], language: str) -> Response:
        result = password_reset.resend_code(public_id=data["public_id"])
        if isinstance(result, password_reset.Resent):
            return Response({"result": "resent"}, status=status.HTTP_202_ACCEPTED)
        return _refused(result.value, language)


class BrowserPasswordResetResendView(_BrowserMixin, AppPasswordResetResendView):
    pass


class AppPasswordResetCompleteView(_PasswordResetFlowView):
    serializer_class = CompleteSerializer

    def act(self, data: dict[str, str], language: str) -> Response:
        result = password_reset.complete_with_code(
            public_id=data["public_id"], code=data["code"], password=data["password"]
        )
        if isinstance(result, password_reset.Completed):
            return Response({"result": "password_reset"}, status=status.HTTP_200_OK)
        if isinstance(result, password_reset.PasswordRejected):
            errors = [
                {
                    "code": code,
                    "message": messages.error_text(
                        _known(code), language, params=_password_params()
                    ),
                }
                for code in result.codes
            ]
            return Response({"errors": {"password": errors}}, status=status.HTTP_400_BAD_REQUEST)
        return _refused(result.value, language)


class BrowserPasswordResetCompleteView(_BrowserMixin, AppPasswordResetCompleteView):
    pass
