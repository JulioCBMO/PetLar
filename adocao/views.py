from datetime import timedelta

from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from . import papeis, services
from .forms import (
    AgendarVistoriaForm,
    AnimalForm,
    BloqueioForm,
    CadastroAdotanteForm,
    FiltroAnimaisForm,
    ParecerForm,
    PeriodoForm,
)
from .models import Adotante, Animal, Pedido, Vistoria
from .permissoes import papel_requerido
from .services import RecusaError

ADOTANTE, VOLUNTARIO, COORDENADOR = papeis.ADOTANTE, papeis.VOLUNTARIO, papeis.COORDENADOR


def _adotante_do_usuario(request):
    adotante = getattr(request.user, "adotante", None)
    if adotante is None:
        raise PermissionDenied
    return adotante


def _executar(request, funcao, *args, ok):
    """Chama uma regra de negócio; traduz RecusaError em mensagem para o usuário."""
    try:
        funcao(*args)
    except RecusaError as exc:
        messages.error(request, str(exc))
        return False
    messages.success(request, ok)
    return True


# ---------- acesso ----------
def cadastro(request):
    form = CadastroAdotanteForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        user = form.save()
        login(request, user)
        messages.success(request, "Cadastro realizado. Bem-vindo(a) ao PetLar!")
        return redirect("inicio")
    return render(request, "registration/cadastro.html", {"form": form})


@login_required
def inicio(request):
    return render(request, "adocao/inicio.html")


# ---------- animais (US-01, US-02) ----------
@login_required
def animal_lista(request):
    form = FiltroAnimaisForm(request.GET)
    animais = Animal.objects.filter(status=Animal.Status.DISPONIVEL)
    if form.is_valid():
        if form.cleaned_data["especie"]:
            animais = animais.filter(especie=form.cleaned_data["especie"])
        if form.cleaned_data["porte"]:
            animais = animais.filter(porte=form.cleaned_data["porte"])
    return render(request, "adocao/animal_lista.html", {"animais": animais, "form": form})


@papel_requerido(COORDENADOR)
def animal_criar(request):
    form = AnimalForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        animal = form.save()
        messages.success(request, f"{animal.nome} foi cadastrado e já está disponível.")
        return redirect("animal_lista")
    return render(request, "adocao/animal_form.html", {"form": form})


# ---------- adotante (US-03, US-08) ----------
@papel_requerido(ADOTANTE)
@require_POST
def animal_solicitar(request, pk):
    adotante = _adotante_do_usuario(request)
    animal = get_object_or_404(Animal, pk=pk)
    ok = _executar(
        request,
        services.solicitar_adocao,
        animal,
        adotante,
        ok=f"Pedido de adoção de {animal.nome} registrado. Aguarde a vistoria.",
    )
    return redirect("meus_pedidos" if ok else "animal_lista")


@papel_requerido(ADOTANTE)
def meus_pedidos(request):
    adotante = _adotante_do_usuario(request)
    pedidos = Pedido.objects.filter(adotante=adotante).select_related("animal")
    return render(request, "adocao/meus_pedidos.html", {"pedidos": pedidos})


# ---------- pedidos e vistorias (US-04, US-05, US-06, US-07) ----------
@papel_requerido(VOLUNTARIO, COORDENADOR)
def pedido_lista(request):
    pedidos = Pedido.objects.select_related("animal", "adotante__user")
    return render(request, "adocao/pedido_lista.html", {"pedidos": pedidos})


@papel_requerido(VOLUNTARIO, COORDENADOR)
def pedido_detalhe(request, pk):
    pedido = get_object_or_404(Pedido.objects.select_related("animal", "adotante__user"), pk=pk)
    contexto = {
        "pedido": pedido,
        "vistorias": pedido.vistorias.select_related("voluntario"),
        "pareceres": Vistoria.Parecer.choices,
        "aguardando": pedido.status == Pedido.Status.AGUARDANDO_VISTORIA,
    }
    return render(request, "adocao/pedido_detalhe.html", contexto)


@papel_requerido(VOLUNTARIO)
@require_POST
def vistoria_agendar(request, pk):
    pedido = get_object_or_404(Pedido, pk=pk)
    form = AgendarVistoriaForm(request.POST)
    if not form.is_valid():
        messages.error(request, "Informe uma data e hora válidas para a vistoria.")
    else:
        _executar(
            request,
            services.agendar_vistoria,
            pedido,
            request.user,
            form.cleaned_data["agendada_para"],
            ok="Vistoria agendada.",
        )
    return redirect("pedido_detalhe", pk=pedido.pk)


@papel_requerido(VOLUNTARIO)
@require_POST
def vistoria_parecer(request, pk):
    vistoria = get_object_or_404(Vistoria, pk=pk)
    form = ParecerForm(request.POST)
    if not form.is_valid():
        messages.error(request, "Escolha o parecer: favorável ou desfavorável.")
    else:
        _executar(
            request,
            services.registrar_parecer,
            vistoria,
            form.cleaned_data["parecer"],
            form.cleaned_data["observacoes"],
            ok="Parecer registrado.",
        )
    return redirect("pedido_detalhe", pk=vistoria.pedido_id)


def _acao_do_coordenador(request, pk, funcao, ok):
    pedido = get_object_or_404(Pedido, pk=pk)
    _executar(request, funcao, pedido, ok=ok)
    return redirect("pedido_detalhe", pk=pedido.pk)


@papel_requerido(COORDENADOR)
@require_POST
def pedido_aprovar(request, pk):
    return _acao_do_coordenador(request, pk, services.aprovar_pedido, "Pedido aprovado.")


@papel_requerido(COORDENADOR)
@require_POST
def pedido_negar(request, pk):
    return _acao_do_coordenador(request, pk, services.negar_pedido, "Pedido negado.")


@papel_requerido(COORDENADOR)
@require_POST
def pedido_concluir(request, pk):
    return _acao_do_coordenador(
        request, pk, services.concluir_adocao, "Adoção concluída. O animal já tem novo tutor."
    )


# ---------- adotantes (US-09) ----------
@papel_requerido(COORDENADOR)
def adotante_lista(request):
    adotantes = Adotante.objects.select_related("user").order_by("user__first_name", "id")
    return render(request, "adocao/adotante_lista.html", {"adotantes": adotantes})


@papel_requerido(COORDENADOR)
@require_POST
def adotante_bloquear(request, pk):
    adotante = get_object_or_404(Adotante, pk=pk)
    form = BloqueioForm(request.POST)
    if not form.is_valid():
        messages.error(request, "Informe o motivo do bloqueio.")
    else:
        _executar(
            request,
            services.bloquear_adotante,
            adotante,
            form.cleaned_data["motivo"],
            ok=f"{adotante} foi bloqueado e não poderá solicitar novas adoções.",
        )
    return redirect("adotante_lista")


# ---------- relatório (US-10) ----------
@papel_requerido(COORDENADOR)
def relatorio_adocoes(request):
    hoje = timezone.localdate()
    form = PeriodoForm(
        request.GET or None, initial={"inicio": hoje - timedelta(days=30), "fim": hoje}
    )
    linhas, total = None, 0
    if form.is_bound and form.is_valid():
        try:
            por_especie = services.adocoes_concluidas_por_especie(
                form.cleaned_data["inicio"], form.cleaned_data["fim"]
            )
        except RecusaError as exc:
            messages.error(request, str(exc))
        else:
            linhas = [(Animal.Especie(e).label, n) for e, n in por_especie.items()]
            total = sum(por_especie.values())
    return render(
        request, "adocao/relatorio.html", {"form": form, "linhas": linhas, "total": total}
    )
