"""Papéis do sistema, implementados como grupos do Django."""

ADOTANTE = "Adotante"
VOLUNTARIO = "Voluntário"
COORDENADOR = "Coordenador"

TODOS = (ADOTANTE, VOLUNTARIO, COORDENADOR)


def tem_papel(user, papel):
    """True se o usuário está autenticado e pertence ao grupo do papel."""
    if not user.is_authenticated:
        return False
    return user.groups.filter(name=papel).exists()
