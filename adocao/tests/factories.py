"""Funções auxiliares para montar cenários nos testes."""

import itertools
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.utils import timezone

from adocao import papeis, services
from adocao.models import Adotante, Animal, Vistoria

_seq = itertools.count(1)
SENHA = "senha-de-teste-123"


def criar_usuario(papel, username=None):
    n = next(_seq)
    user = get_user_model().objects.create_user(
        username=username or f"user{n}", password=SENHA, first_name=f"Nome{n}"
    )
    grupo, _ = Group.objects.get_or_create(name=papel)
    user.groups.add(grupo)
    return user


def criar_adotante(bloqueado=False, username=None):
    user = criar_usuario(papeis.ADOTANTE, username=username)
    return Adotante.objects.create(user=user, bloqueado=bloqueado)


def criar_voluntario(username=None):
    return criar_usuario(papeis.VOLUNTARIO, username=username)


def criar_coordenador(username=None):
    return criar_usuario(papeis.COORDENADOR, username=username)


def criar_animal(**kwargs):
    n = next(_seq)
    dados = {
        "nome": f"Animal{n}",
        "especie": Animal.Especie.CAO,
        "porte": Animal.Porte.MEDIO,
        "idade_meses": 24,
        "saude": "Vacinado e vermifugado",
    }
    dados.update(kwargs)
    return Animal.objects.create(**dados)


def amanha():
    return timezone.now() + timedelta(days=1)


def criar_pedido(animal=None, adotante=None):
    return services.solicitar_adocao(animal or criar_animal(), adotante or criar_adotante())


def criar_pedido_com_parecer(parecer, observacoes="ok"):
    """Pedido aguardando vistoria cuja vistoria já tem o parecer informado."""
    pedido = criar_pedido()
    vistoria = services.agendar_vistoria(pedido, criar_voluntario(), amanha())
    services.registrar_parecer(vistoria, parecer, observacoes)
    return pedido


def criar_pedido_aprovado():
    pedido = criar_pedido_com_parecer(Vistoria.Parecer.FAVORAVEL)
    return services.aprovar_pedido(pedido)
