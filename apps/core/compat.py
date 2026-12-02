from django.conf import settings
from django.urls import set_script_prefix


class FlaskRequestAdapter:
    """Expose Flask-style request aliases after Django resolves the incoming route."""
    def __init__(self, get_response):
        self.get_response = get_response

    @staticmethod
    def _set_route_context(request):
        match = request.resolver_match
        request.endpoint = match.url_name if match else None
        request.view_args = match.kwargs if match else {}

    def __call__(self, request):
        script_name = settings.SITE_BASE_PATH or request.META.get("SCRIPT_NAME", "")
        set_script_prefix(script_name.rstrip("/") + "/" if script_name else "/")
        self._set_route_context(request)
        return self.get_response(request)

    def process_view(self, request, view_func, view_args, view_kwargs):
        self._set_route_context(request)
        request.args = request.GET
        request.form = request.POST
        request.files = request.FILES
        request.script_name = settings.SITE_BASE_PATH or request.META.get("SCRIPT_NAME", "")
        return None