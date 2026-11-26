import logging

from rest_framework.throttling import AnonRateThrottle, SimpleRateThrottle, UserRateThrottle

logger = logging.getLogger(__name__)


class LoggedThrottleMixin:
    def allow_request(self, request, view):
        allowed = super().allow_request(request, view)
        if not allowed:
            logger.warning('Rate limit reached for scope=%s', self.scope)
        return allowed


class CatalogAnonRateThrottle(LoggedThrottleMixin, AnonRateThrottle):
    scope = 'catalog'


class CatalogUserRateThrottle(LoggedThrottleMixin, UserRateThrottle):
    scope = 'user'


class CheckoutRateThrottle(LoggedThrottleMixin, UserRateThrottle):
    scope = 'checkout'


class SearchRateThrottle(LoggedThrottleMixin, SimpleRateThrottle):
    scope = 'search'

    def get_cache_key(self, request, view):
        if not request.user.is_authenticated:
            ident = self.get_ident(request)
        else:
            ident = request.user.pk
        return self.cache_format % {'scope': self.scope, 'ident': ident}
