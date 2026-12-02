from unittest import mock

from django.http import HttpRequest, HttpResponse
from django.test import RequestFactory

from apps.observability.middleware import MetricsMiddleware


def _run(path: str, response: HttpResponse, client: mock.Mock) -> HttpResponse:
    def handler(_request: HttpRequest) -> HttpResponse:
        return response

    middleware = MetricsMiddleware(handler)
    request = RequestFactory().get(path)
    with mock.patch("apps.observability.metrics._redis_client", return_value=client):
        return middleware(request)


def test_middleware_counts_5xx_as_errors() -> None:
    client = mock.Mock()

    response = _run("/api/app/v1/auth/login", HttpResponse(status=503), client)

    assert response.status_code == 503
    assert client.incr.call_count == 2
    client.incr.assert_any_call(mock.ANY)
    assert client.incr.call_args_list[1].args[0].endswith(":errors")


def test_middleware_ignores_4xx_as_errors() -> None:
    client = mock.Mock()

    _run("/api/app/v1/auth/login", HttpResponse(status=404), client)

    assert client.incr.call_count == 1
    assert client.incr.call_args_list[0].args[0].endswith(":total")


def test_middleware_excludes_health_and_observability() -> None:
    client = mock.Mock()

    _run("/api/health/", HttpResponse(status=500), client)
    _run("/api/observability/status/", HttpResponse(status=500), client)

    assert client.incr.call_count == 0


def test_middleware_records_auth_latency() -> None:
    client = mock.Mock()

    _run("/api/browser/v1/registration", HttpResponse(status=200), client)

    assert client.rpush.call_count == 1
    assert client.rpush.call_args_list[0].args[0].endswith(":auth")
    assert isinstance(client.rpush.call_args_list[0].args[1], float)


def test_middleware_skips_latency_for_other_routes() -> None:
    client = mock.Mock()

    _run("/api/companies/", HttpResponse(status=200), client)

    assert client.rpush.call_count == 0
    assert client.incr.call_count == 1


def test_middleware_survives_store_failure() -> None:
    with mock.patch("apps.observability.metrics._redis_client", side_effect=OSError("redis down")):

        def handler(_request: HttpRequest) -> HttpResponse:
            return HttpResponse(status=200)

        middleware = MetricsMiddleware(handler)
        response = middleware(RequestFactory().get("/api/app/v1/auth/login"))

    assert response.status_code == 200
