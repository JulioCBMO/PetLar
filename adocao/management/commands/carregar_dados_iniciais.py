"""Carrega os dados de validação do PetLar (contas por papel, animais e cenários).

Idempotente: se a conta ``coordenador`` já existe, não faz nada.
Chamado automaticamente pelo docker-entrypoint.sh.
"""

from datetime import timedelta

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from adocao import papeis, services
from adocao.models import Adotante, Animal, Pedido, Vistoria

SENHA_PADRAO = "petlar123"

# (nome, espécie, porte, idade em meses, saúde)
ANIMAIS = [
    # --- usados nos cenários (ver _cenarios) ---
    ("Thor", "cao", "grande", 36, "Vacinado, castrado"),
    ("Luna", "cao", "medio", 24, "Vacinada, castrada"),
    ("Mel", "cao", "pequeno", 12, "Vacinada, vermifugada"),
    ("Bidu", "cao", "pequeno", 48, "Saudável, castrado"),
    ("Nina", "gato", "pequeno", 10, "Vacinada, castrada"),
    ("Pipoca", "gato", "pequeno", 18, "Vacinada"),
    ("Rex", "cao", "grande", 60, "Tratamento de pele concluído"),
    ("Mia", "gato", "pequeno", 14, "Vacinada, castrada"),
    ("Tom", "gato", "medio", 30, "Vacinado, castrado"),
    ("Lola", "cao", "medio", 20, "Vacinada, castrada"),
    ("Fred", "outro", "pequeno", 8, "Coelho saudável"),
    # --- disponíveis para adoção ---
    ("Bob", "cao", "medio", 22, "Vacinado"),
    ("Pretinha", "cao", "pequeno", 15, "Vacinada, castrada"),
    ("Mingau", "gato", "pequeno", 6, "Filhote, vermifugado"),
    ("Zeca", "cao", "grande", 40, "Vacinado, castrado"),
    ("Amora", "gato", "medio", 26, "Castrada, saudável"),
    ("Fofura", "gato", "pequeno", 9, "Filhote, vacinada"),
    ("Simba", "gato", "medio", 32, "Castrado, FIV negativo"),
    ("Nala", "cao", "grande", 28, "Vacinada, castrada"),
    ("Toby", "cao", "pequeno", 72, "Idoso, saudável"),
    ("Jade", "cao", "medio", 17, "Vacinada, vermifugada"),
    ("Chico", "outro", "pequeno", 12, "Porquinho-da-índia saudável"),
    ("Lili", "gato", "pequeno", 11, "Vacinada"),
    ("Max", "cao", "grande", 54, "Vacinado, castrado"),
    ("Frida", "cao", "pequeno", 19, "Vacinada, castrada"),
    ("Paçoca", "cao", "medio", 13, "Vacinada, vermifugada"),
    ("Tigre", "gato", "grande", 38, "Castrado, vacinado"),
    ("Cacau", "cao", "pequeno", 7, "Filhote, vacinada"),
    ("Biscoito", "outro", "pequeno", 10, "Coelho vacinado"),
    ("Cléo", "gato", "medio", 21, "Castrada, vacinada"),
]

USUARIOS_ADOTANTES = [
    ("ana", "Ana Souza"),  # sem pedidos: use na demonstração das recusas
    ("bruno", "Bruno Lima"),
    ("carla", "Carla Dias"),
    ("eduarda", "Eduarda Reis"),
    ("fabio", "Fábio Nunes"),
    ("gabi", "Gabriela Alves"),
    ("helena", "Helena Costa"),
    ("diego", "Diego Pires"),  # bloqueado (R3)
]


class Command(BaseCommand):
    help = "Carrega contas por papel, animais e cenários para validação do PetLar."

    def handle(self, *args, **options):
        User = get_user_model()
        if User.objects.filter(username="coordenador").exists():
            self.stdout.write("Dados iniciais já carregados. Nada a fazer.")
            return
        with transaction.atomic():
            self._contas()
            self._animais()
            self._cenarios()
        self.stdout.write(self.style.SUCCESS("Dados iniciais carregados."))

    # ---------- contas ----------
    def _usuario(self, username, nome, papel):
        user = get_user_model().objects.create_user(
            username=username, password=SENHA_PADRAO, first_name=nome
        )
        grupo, _ = Group.objects.get_or_create(name=papel)
        user.groups.add(grupo)
        return user

    def _contas(self):
        self.coordenador = self._usuario("coordenador", "Coordenadora Marta", papeis.COORDENADOR)
        self.voluntario = self._usuario("voluntario", "Voluntário Paulo", papeis.VOLUNTARIO)
        self.adotantes = {}
        for username, nome in USUARIOS_ADOTANTES:
            user = self._usuario(username, nome, papeis.ADOTANTE)
            self.adotantes[username] = Adotante.objects.create(user=user)

    # ---------- animais ----------
    def _animais(self):
        for nome, especie, porte, idade, saude in ANIMAIS:
            Animal.objects.create(
                nome=nome, especie=especie, porte=porte, idade_meses=idade, saude=saude
            )

    # ---------- cenários ----------
    def _animal(self, nome):
        return Animal.objects.get(nome=nome)

    def _com_parecer(self, nome, adotante, parecer, observacoes):
        pedido = services.solicitar_adocao(self._animal(nome), adotante)
        vistoria = services.agendar_vistoria(
            pedido, self.voluntario, timezone.now() + timedelta(days=2)
        )
        services.registrar_parecer(vistoria, parecer, observacoes)
        return pedido

    def _adocao_concluida(self, nome, adotante, dias_atras):
        pedido = self._com_parecer(nome, adotante, Vistoria.Parecer.FAVORAVEL, "Ambiente adequado")
        services.aprovar_pedido(pedido)
        services.concluir_adocao(pedido)
        Pedido.objects.filter(pk=pedido.pk).update(
            concluido_em=timezone.now() - timedelta(days=dias_atras)
        )

    def _cenarios(self):
        a = self.adotantes
        favoravel, desfavoravel = Vistoria.Parecer.FAVORAVEL, Vistoria.Parecer.DESFAVORAVEL

        # R1 — animal indisponível: Thor (processo em andamento) e Luna (já adotada)
        services.solicitar_adocao(self._animal("Thor"), a["bruno"])
        self._adocao_concluida("Luna", a["carla"], dias_atras=3)

        # R2 — aprovar sem vistoria favorável
        services.solicitar_adocao(self._animal("Mel"), a["eduarda"])  # sem vistoria
        self._com_parecer("Bidu", a["fabio"], desfavoravel, "Sem cercamento no quintal")
        self._com_parecer("Nina", a["gabi"], favoravel, "Apartamento telado")  # pronto p/ aprovar
        pipoca = self._com_parecer("Pipoca", a["helena"], favoravel, "Casa segura")
        services.aprovar_pedido(pipoca)  # pronto para concluir

        # R3 — adotante bloqueado
        services.bloquear_adotante(a["diego"], "Devolveu o animal sem aviso à ONG")

        # Histórico para o relatório (US-10)
        self._adocao_concluida("Rex", a["carla"], dias_atras=40)
        self._adocao_concluida("Mia", a["bruno"], dias_atras=25)
        self._adocao_concluida("Tom", a["gabi"], dias_atras=12)
        self._adocao_concluida("Lola", a["helena"], dias_atras=8)
        self._adocao_concluida("Fred", a["fabio"], dias_atras=5)
