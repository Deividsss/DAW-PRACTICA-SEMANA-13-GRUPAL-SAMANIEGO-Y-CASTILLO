import logging

from rest_framework.throttling import AnonRateThrottle, UserRateThrottle


logger = logging.getLogger("biblioteca_xxxx.throttling")


class LoggingThrottleMixin:
    def allow_request(self, request, view):
        self._throttle_request = request
        return super().allow_request(request, view)

    def throttle_failure(self):
        request = self._throttle_request
        user = getattr(request, "user", None)
        actor = getattr(user, "username", None) or self.get_ident(request)
        logger.warning(
            "API throttle limit exceeded: scope=%s actor=%s path=%s",
            self.scope,
            actor,
            request.path,
        )
        return super().throttle_failure()


class LoggingAnonRateThrottle(LoggingThrottleMixin, AnonRateThrottle):
    pass


class LoggingUserRateThrottle(LoggingThrottleMixin, UserRateThrottle):
    pass


class BurstRateThrottle(LoggingThrottleMixin, UserRateThrottle):
    scope = "burst"
