import logging
import time

log = logging.getLogger("core.http")


class TimingMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        start = time.monotonic()
        resp = self.get_response(request)
        if request.path.startswith("/api/"):
            ms = int((time.monotonic() - start) * 1000)
            log.info("%s %s status=%s duration_ms=%s", request.method, request.path, resp.status_code, ms)
        return resp
