from slowapi import Limiter
from slowapi.util import get_remote_address

# Memory storage is suitable only for a single API process. Production deployments
# with multiple workers or replicas must move this limiter to shared Redis storage
# or enforce equivalent limits at the trusted ingress.
limiter = Limiter(
    key_func=get_remote_address,
    storage_uri="memory://",
    headers_enabled=True,
)
