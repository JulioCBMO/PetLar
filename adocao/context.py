from . import papeis


def papeis_do_usuario(request):
    """Disponibiliza nos templates o papel do usuário (para montar o menu)."""
    user = request.user
    return {
        "eh_adotante": papeis.tem_papel(user, papeis.ADOTANTE),
        "eh_voluntario": papeis.tem_papel(user, papeis.VOLUNTARIO),
        "eh_coordenador": papeis.tem_papel(user, papeis.COORDENADOR),
    }
