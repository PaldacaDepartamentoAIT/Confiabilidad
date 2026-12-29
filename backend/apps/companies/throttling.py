import math
import time

from django.conf import settings
from django.core.cache import cache

from apps.accounts.throttling import Verdict

_HOUR = 3600.0
_DEFAULT_INVITE_RATE_IP_PER_HOUR = 60


def check_invite_ip(ip: str, *, now: float | None = None, record: bool = True) -> Verdict:
    moment = time.time() if now is None else now
    per_hour = int(
        getattr(settings, "COMPANY_INVITE_RATE_IP_PER_HOUR", _DEFAULT_INVITE_RATE_IP_PER_HOUR)
    )
    key = f"company-invite-rate:ip:{ip}"
    stamps = [stamp for stamp in cache.get(key, []) if stamp > moment - _HOUR]
    if per_hour <= 0:
        return Verdict(allowed=False, retry_after=math.ceil(_HOUR))
    if len(stamps) >= per_hour:
        wait = stamps[-per_hour] + _HOUR - moment
        return Verdict(allowed=False, retry_after=max(1, math.ceil(wait)))
    if record:
        cache.set(key, [*stamps, moment], timeout=int(_HOUR))
    return Verdict(allowed=True, retry_after=0)
