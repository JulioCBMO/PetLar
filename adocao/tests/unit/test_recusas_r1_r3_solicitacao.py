"""US-03 (R1: animal indisponível) e US-09/R3 (adotante bloqueado)."""

from django.db import IntegrityError, transaction
from django.test import TestCase

from adocao import services
from adocao.models import Animal, Pedido
from adocao.tests import factories


class SolicitarAdocaoTest(TestCase):
    def test_caminho_feliz_cria_pedido_e_reserva_animal(self):
        animal, adotante = factories.criar_animal(), factories.criar_adotante()

        pedido = services.solicitar_adocao(animal, adotante)

        self.assertEqual(pedido.status, Pedido.Status.AGUARDANDO_VISTORIA)
        animal.refresh_from_db()
        self.assertEqual(animal.status, Animal.Status.EM_PROCESSO)
        self.assertEqual(Pedido.objects.count(), 1)

    # ---- R1 ----
    def test_r1_recusa_animal_com_processo_em_andamento(self):
        animal = factories.criar_animal()
        services.solicitar_adocao(animal, factories.criar_adotante())

        with self.assertRaisesMessage(services.RecusaError, services.MSG_ANIMAL_EM_PROCESSO):
            services.solicitar_adocao(animal, factories.criar_adotante())

        self.assertEqual(Pedido.objects.filter(animal=animal).count(), 1)

    def test_r1_recusa_animal_ja_adotado(self):
        animal = factories.criar_animal(status=Animal.Status.ADOTADO)

        with self.assertRaisesMessage(services.RecusaError, services.MSG_ANIMAL_ADOTADO):
            services.solicitar_adocao(animal, factories.criar_adotante())

        self.assertEqual(Pedido.objects.count(), 0)
        animal.refresh_from_db()
        self.assertEqual(animal.status, Animal.Status.ADOTADO)

    def test_r1_usa_estado_do_banco_e_nao_do_objeto_em_memoria(self):
        animal = factories.criar_animal()
        copia_velha = Animal.objects.get(pk=animal.pk)
        services.solicitar_adocao(animal, factories.criar_adotante())

        with self.assertRaises(services.RecusaError):
            services.solicitar_adocao(copia_velha, factories.criar_adotante())

    def test_r1_restricao_no_banco_impede_dois_pedidos_em_andamento(self):
        animal = factories.criar_animal()
        Pedido.objects.create(animal=animal, adotante=factories.criar_adotante())
        with self.assertRaises(IntegrityError), transaction.atomic():
            Pedido.objects.create(animal=animal, adotante=factories.criar_adotante())

    def test_r1_corrida_no_banco_vira_recusa(self):
        """Se a restrição do banco dispara (corrida), o usuário ainda vê a mensagem de R1."""
        animal = factories.criar_animal()
        Pedido.objects.create(animal=animal, adotante=factories.criar_adotante())
        # animal ainda consta como disponível em memória/banco: simula a janela da corrida
        with self.assertRaisesMessage(services.RecusaError, services.MSG_ANIMAL_EM_PROCESSO):
            services.solicitar_adocao(animal, factories.criar_adotante())

    # ---- R3 ----
    def test_r3_recusa_adotante_bloqueado(self):
        animal = factories.criar_animal()
        adotante = factories.criar_adotante(bloqueado=True)

        with self.assertRaisesMessage(services.RecusaError, services.MSG_ADOTANTE_BLOQUEADO):
            services.solicitar_adocao(animal, adotante)

        self.assertEqual(Pedido.objects.count(), 0)
        animal.refresh_from_db()
        self.assertEqual(animal.status, Animal.Status.DISPONIVEL)

    def test_r3_bloqueio_vale_mesmo_com_objeto_desatualizado(self):
        adotante = factories.criar_adotante()
        copia = type(adotante).objects.get(pk=adotante.pk)
        services.bloquear_adotante(adotante, "devolveu o animal")

        with self.assertRaises(services.RecusaError):
            services.solicitar_adocao(factories.criar_animal(), copia)
