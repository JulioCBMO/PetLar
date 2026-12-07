"""US-09 (bloqueio) e US-10 (relatório)."""

from datetime import date, timedelta

from django.test import TestCase
from django.utils import timezone

from adocao import services
from adocao.models import Animal, Pedido
from adocao.tests import factories


class BloquearAdotanteTest(TestCase):
    def test_bloquear_registra_motivo_e_data(self):
        adotante = factories.criar_adotante()
        services.bloquear_adotante(adotante, "maus-tratos")
        adotante.refresh_from_db()
        self.assertTrue(adotante.bloqueado)
        self.assertEqual(adotante.motivo_bloqueio, "maus-tratos")
        self.assertIsNotNone(adotante.bloqueado_em)

    def test_bloquear_encerra_pedidos_em_andamento_e_libera_animais(self):
        adotante = factories.criar_adotante()
        pedido = factories.criar_pedido(adotante=adotante)
        aprovado = factories.criar_pedido_aprovado()
        aprovado.adotante = adotante
        aprovado.save(update_fields=["adotante"])

        services.bloquear_adotante(adotante, "devolveu o animal")

        for p in (pedido, aprovado):
            p.refresh_from_db()
            self.assertEqual(p.status, Pedido.Status.NEGADO)
            self.assertEqual(p.animal.status, Animal.Status.DISPONIVEL)

    def test_bloquear_preserva_adocoes_ja_concluidas(self):
        adotante = factories.criar_adotante()
        pedido = factories.criar_pedido_aprovado()
        pedido.adotante = adotante
        pedido.save(update_fields=["adotante"])
        services.concluir_adocao(pedido)

        services.bloquear_adotante(adotante, "motivo")

        pedido.refresh_from_db()
        self.assertEqual(pedido.status, Pedido.Status.CONCLUIDO)
        self.assertEqual(pedido.animal.status, Animal.Status.ADOTADO)

    def test_bloquear_duas_vezes_e_recusado(self):
        adotante = factories.criar_adotante(bloqueado=True)
        with self.assertRaisesMessage(services.RecusaError, services.MSG_ADOTANTE_JA_BLOQUEADO):
            services.bloquear_adotante(adotante, "x")


class RelatorioTest(TestCase):
    def _adocao(self, especie, quando):
        animal = factories.criar_animal(especie=especie)
        pedido = factories.criar_pedido(animal=animal)
        pedido.status = Pedido.Status.APROVADO
        pedido.save(update_fields=["status"])
        services.concluir_adocao(pedido)
        Pedido.objects.filter(pk=pedido.pk).update(concluido_em=quando)

    def test_conta_por_especie_dentro_do_periodo(self):
        agora = timezone.now()
        self._adocao(Animal.Especie.CAO, agora)
        self._adocao(Animal.Especie.CAO, agora)
        self._adocao(Animal.Especie.GATO, agora)
        self._adocao(Animal.Especie.GATO, agora - timedelta(days=60))  # fora do período

        hoje = timezone.localdate()
        resultado = services.adocoes_concluidas_por_especie(hoje - timedelta(days=1), hoje)

        self.assertEqual(resultado, {"cao": 2, "gato": 1})

    def test_ignora_pedidos_nao_concluidos(self):
        factories.criar_pedido()
        hoje = timezone.localdate()
        self.assertEqual(services.adocoes_concluidas_por_especie(hoje, hoje), {})

    def test_periodo_invertido_e_recusado(self):
        with self.assertRaisesMessage(services.RecusaError, services.MSG_PERIODO_INVALIDO):
            services.adocoes_concluidas_por_especie(date(2026, 12, 2), date(2026, 12, 1))
