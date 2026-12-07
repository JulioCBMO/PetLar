from functools import wraps

from django.contrib.auth.views import redirect_to_login
from django.core.exceptions import PermissionDenied

from . import papeis


def papel_requerido(*permitidos):
    """Anônimo → login; autenticado sem um dos papéis → 403."""

    def decorador(view):
        @wraps(view)
        def envoltorio(request, *args, **kwargs):
            if not request.user.is_authenticated:
                return redirect_to_login(request.get_full_path())
            if not any(papeis.tem_papel(request.user, p) for p in permitidos):
                raise PermissionDenied
            return view(request, *args, **kwargs)

        return envoltorio

    return decorador
