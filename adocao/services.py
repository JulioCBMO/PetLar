"""Regras de negócio do PetLar.

Tudo que o sistema "não pode deixar acontecer" mora aqui, para que telas e API
(se houver) se comportem igual. Toda recusa levanta ``RecusaError`` com uma
mensagem pronta para ser mostrada ao usuário.

As três recusas das histórias de usuário:
    R1 (US-03) - solicitar_adocao: animal indisponível
    R2 (US-06) - aprovar_pedido: sem vistoria com parecer favorável
    R3 (US-09) - solicitar_adocao: adotante bloqueado
"""

from django.db import IntegrityError, transaction
from django.db.models import Count
from django.utils import timezone

from .models import Animal, Pedido, Vistoria

MSG_ANIMAL_EM_PROCESSO = "Este animal já possui um processo de adoção em andamento."
MSG_ANIMAL_ADOTADO = "Este animal já foi adotado."
MSG_ADOTANTE_BLOQUEADO = "Seu cadastro está bloqueado e não pode solicitar adoções."
MSG_SEM_VISTORIA_FAVORAVEL = (
    "Não é possível aprovar: o pedido não tem vistoria com parecer favorável."
)
MSG_PEDIDO_NAO_AGUARDA = "Este pedido não está mais aguardando vistoria."
MSG_PEDIDO_NAO_APROVADO = "Só é possível concluir uma adoção de pedido aprovado."
MSG_PARECER_INVALIDO = "Parecer inválido: use favorável ou desfavorável."
MSG_ADOTANTE_JA_BLOQUEADO = "Este adotante já está bloqueado."
MSG_PERIODO_INVALIDO = "A data inicial não pode ser posterior à data final."


class RecusaError(Exception):
    """Operação recusada por regra de negócio. A mensagem é para o usuário."""


@transaction.atomic
def solicitar_adocao(animal, adotante):
    """US-03. Recusas: R3 (adotante bloqueado) e R1 (animal indisponível)."""
    adotante.refresh_from_db(fields=["bloqueado"])
    animal.refresh_from_db(fields=["status"])

    if adotante.bloqueado:
        raise RecusaError(MSG_ADOTANTE_BLOQUEADO)
    if animal.status == Animal.Status.EM_PROCESSO:
        raise RecusaError(MSG_ANIMAL_EM_PROCESSO)
    if animal.status == Animal.Status.ADOTADO:
        raise RecusaError(MSG_ANIMAL_ADOTADO)

    try:
        with transaction.atomic():
            pedido = Pedido.objects.create(animal=animal, adotante=adotante)
    except IntegrityError as exc:  # corrida: outro pedido entrou primeiro
        raise RecusaError(MSG_ANIMAL_EM_PROCESSO) from exc

    animal.status = Animal.Status.EM_PROCESSO
    animal.save(update_fields=["status"])
    return pedido


@transaction.atomic
def agendar_vistoria(pedido, voluntario, agendada_para):
    """US-04."""
    pedido.refresh_from_db(fields=["status"])
    if pedido.status != Pedido.Status.AGUARDANDO_VISTORIA:
        raise RecusaError(MSG_PEDIDO_NAO_AGUARDA)
    return Vistoria.objects.create(
        pedido=pedido, voluntario=voluntario, agendada_para=agendada_para
    )


@transaction.atomic
def registrar_parecer(vistoria, parecer, observacoes=""):
    """US-05."""
    if parecer not in Vistoria.Parecer.values:
        raise RecusaError(MSG_PARECER_INVALIDO)
    pedido = vistoria.pedido
    pedido.refresh_from_db(fields=["status"])
    if pedido.status != Pedido.Status.AGUARDANDO_VISTORIA:
        raise RecusaError(MSG_PEDIDO_NAO_AGUARDA)
    vistoria.parecer = parecer
    vistoria.observacoes = observacoes
    vistoria.registrado_em = timezone.now()
    vistoria.save(update_fields=["parecer", "observacoes", "registrado_em"])
    return vistoria


def ultimo_parecer(pedido):
    """Parecer mais recente já registrado para o pedido (ou None)."""
    vistoria = pedido.vistorias.exclude(parecer="").order_by("-registrado_em", "-id").first()
    return vistoria.parecer if vistoria else None


@transaction.atomic
def aprovar_pedido(pedido):
    """US-06. Recusa R2: exige vistoria cujo parecer mais recente seja favorável."""
    pedido.refresh_from_db(fields=["status"])
    if pedido.status != Pedido.Status.AGUARDANDO_VISTORIA:
        raise RecusaError(MSG_PEDIDO_NAO_AGUARDA)
    if ultimo_parecer(pedido) != Vistoria.Parecer.FAVORAVEL:
        raise RecusaError(MSG_SEM_VISTORIA_FAVORAVEL)
    pedido.status = Pedido.Status.APROVADO
    pedido.decidido_em = timezone.now()
    pedido.save(update_fields=["status", "decidido_em"])
    return pedido


@transaction.atomic
def negar_pedido(pedido):
    """US-06. Negar é sempre permitido enquanto aguarda vistoria; o animal volta à lista."""
    pedido.refresh_from_db(fields=["status"])
    if pedido.status != Pedido.Status.AGUARDANDO_VISTORIA:
        raise RecusaError(MSG_PEDIDO_NAO_AGUARDA)
    _encerrar_negado(pedido)
    return pedido


@transaction.atomic
def concluir_adocao(pedido):
    """US-07."""
    pedido.refresh_from_db(fields=["status"])
    if pedido.status != Pedido.Status.APROVADO:
        raise RecusaError(MSG_PEDIDO_NAO_APROVADO)
    agora = timezone.now()
    pedido.status = Pedido.Status.CONCLUIDO
    pedido.concluido_em = agora
    pedido.save(update_fields=["status", "concluido_em"])
    animal = pedido.animal
    animal.status = Animal.Status.ADOTADO
    animal.tutor = pedido.adotante
    animal.save(update_fields=["status", "tutor"])
    return pedido


@transaction.atomic
def bloquear_adotante(adotante, motivo):
    """US-09. Bloqueia e encerra os pedidos em andamento do adotante."""
    adotante.refresh_from_db(fields=["bloqueado"])
    if adotante.bloqueado:
        raise RecusaError(MSG_ADOTANTE_JA_BLOQUEADO)
    adotante.bloqueado = True
    adotante.motivo_bloqueio = motivo
    adotante.bloqueado_em = timezone.now()
    adotante.save(update_fields=["bloqueado", "motivo_bloqueio", "bloqueado_em"])
    em_andamento = adotante.pedidos.filter(
        status__in=[Pedido.Status.AGUARDANDO_VISTORIA, Pedido.Status.APROVADO]
    ).select_related("animal")
    for pedido in em_andamento:
        _encerrar_negado(pedido)
    return adotante


def adocoes_concluidas_por_especie(inicio, fim):
    """US-10. ``inicio`` e ``fim`` são datas (inclusivas). Retorna {especie: total}."""
    if inicio > fim:
        raise RecusaError(MSG_PERIODO_INVALIDO)
    linhas = (
        Pedido.objects.filter(
            status=Pedido.Status.CONCLUIDO,
            concluido_em__date__gte=inicio,
            concluido_em__date__lte=fim,
        )
        .values("animal__especie")
        .annotate(total=Count("id"))
        .order_by("animal__especie")
    )
    return {linha["animal__especie"]: linha["total"] for linha in linhas}


def _encerrar_negado(pedido):
    pedido.status = Pedido.Status.NEGADO
    pedido.decidido_em = timezone.now()
    pedido.save(update_fields=["status", "decidido_em"])
    animal = pedido.animal
    animal.status = Animal.Status.DISPONIVEL
    animal.save(update_fields=["status"])


__all__ = [
    "RecusaError",
    "adocoes_concluidas_por_especie",
    "agendar_vistoria",
    "aprovar_pedido",
    "bloquear_adotante",
    "concluir_adocao",
    "negar_pedido",
    "registrar_parecer",
    "solicitar_adocao",
    "ultimo_parecer",
]
