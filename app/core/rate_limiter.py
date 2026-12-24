
import os

from slowapi import Limiter
from slowapi.util import get_remote_address


limiter = Limiter(
    key_func=get_remote_address,
    storage_uri=os.getenv(
        "RATE_LIMIT_STORAGE_URI",
        "memory://"
    ),
    strategy="moving-window"
)


def enforce_rate_limit(request, scope, identity, maximum):
    storage = limiter.limiter

    from limits import parse
    from fastapi import HTTPException

    limit = parse(f"{maximum}/minute")

    allowed = storage.hit(
        limit,
        "finsight",
        scope,
        str(identity)
    )

    if not allowed:
        raise HTTPException(
            status_code=429,
            detail="Too many requests. Please try again later.",
            headers={"Retry-After": "60"}
        )


def limit_ip(request, scope, maximum):
    enforce_rate_limit(
        request,
        scope,
        get_remote_address(request),
        maximum
    )


def limit_user(request, scope, user_id, maximum):
    enforce_rate_limit(
        request,
        scope,
        user_id,
        maximum
    )
