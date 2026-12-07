"""US-04, US-05, US-06 (R2), US-07."""

from django.test import TestCase

from adocao import services
from adocao.models import Animal, Pedido, Vistoria
from adocao.tests import factories


class VistoriaTest(TestCase):
    def test_agendar_vistoria(self):
        pedido, voluntario = factories.criar_pedido(), factories.criar_voluntario()
        vistoria = services.agendar_vistoria(pedido, voluntario, factories.amanha())
        self.assertEqual(vistoria.pedido, pedido)
        self.assertFalse(vistoria.tem_parecer)

    def test_agendar_recusa_pedido_que_nao_aguarda_vistoria(self):
        pedido = factories.criar_pedido()
        services.negar_pedido(pedido)
        with self.assertRaisesMessage(services.RecusaError, services.MSG_PEDIDO_NAO_AGUARDA):
            services.agendar_vistoria(pedido, factories.criar_voluntario(), factories.amanha())
        self.assertEqual(Vistoria.objects.count(), 0)

    def test_registrar_parecer(self):
        pedido = factories.criar_pedido()
        vistoria = services.agendar_vistoria(
            pedido, factories.criar_voluntario(), factories.amanha()
        )
        services.registrar_parecer(vistoria, Vistoria.Parecer.FAVORAVEL, "Casa com quintal")
        vistoria.refresh_from_db()
        self.assertEqual(vistoria.parecer, Vistoria.Parecer.FAVORAVEL)
        self.assertEqual(vistoria.observacoes, "Casa com quintal")
        self.assertIsNotNone(vistoria.registrado_em)

    def test_registrar_parecer_invalido_e_recusado(self):
        pedido = factories.criar_pedido()
        vistoria = services.agendar_vistoria(
            pedido, factories.criar_voluntario(), factories.amanha()
        )
        with self.assertRaisesMessage(services.RecusaError, services.MSG_PARECER_INVALIDO):
            services.registrar_parecer(vistoria, "talvez")
        vistoria.refresh_from_db()
        self.assertFalse(vistoria.tem_parecer)

    def test_registrar_parecer_recusa_pedido_que_nao_aguarda(self):
        pedido = factories.criar_pedido()
        vistoria = services.agendar_vistoria(
            pedido, factories.criar_voluntario(), factories.amanha()
        )
        services.negar_pedido(pedido)
        with self.assertRaisesMessage(services.RecusaError, services.MSG_PEDIDO_NAO_AGUARDA):
            services.registrar_parecer(vistoria, Vistoria.Parecer.FAVORAVEL)

    def test_ultimo_parecer_sem_vistoria_ou_sem_parecer(self):
        pedido = factories.criar_pedido()
        self.assertIsNone(services.ultimo_parecer(pedido))
        services.agendar_vistoria(pedido, factories.criar_voluntario(), factories.amanha())
        self.assertIsNone(services.ultimo_parecer(pedido))


class AprovarPedidoR2Test(TestCase):
    def assertPedidoIntacto(self, pedido):
        pedido.refresh_from_db()
        self.assertEqual(pedido.status, Pedido.Status.AGUARDANDO_VISTORIA)
        self.assertIsNone(pedido.decidido_em)

    def test_caminho_feliz_com_parecer_favoravel(self):
        pedido = factories.criar_pedido_com_parecer(Vistoria.Parecer.FAVORAVEL)
        services.aprovar_pedido(pedido)
        pedido.refresh_from_db()
        self.assertEqual(pedido.status, Pedido.Status.APROVADO)
        self.assertIsNotNone(pedido.decidido_em)

    def test_r2_recusa_pedido_sem_vistoria(self):
        pedido = factories.criar_pedido()
        with self.assertRaisesMessage(services.RecusaError, services.MSG_SEM_VISTORIA_FAVORAVEL):
            services.aprovar_pedido(pedido)
        self.assertPedidoIntacto(pedido)

    def test_r2_recusa_vistoria_agendada_sem_parecer(self):
        pedido = factories.criar_pedido()
        services.agendar_vistoria(pedido, factories.criar_voluntario(), factories.amanha())
        with self.assertRaisesMessage(services.RecusaError, services.MSG_SEM_VISTORIA_FAVORAVEL):
            services.aprovar_pedido(pedido)
        self.assertPedidoIntacto(pedido)

    def test_r2_recusa_parecer_desfavoravel(self):
        pedido = factories.criar_pedido_com_parecer(Vistoria.Parecer.DESFAVORAVEL)
        with self.assertRaisesMessage(services.RecusaError, services.MSG_SEM_VISTORIA_FAVORAVEL):
            services.aprovar_pedido(pedido)
        self.assertPedidoIntacto(pedido)

    def test_r2_vale_o_parecer_mais_recente(self):
        pedido = factories.criar_pedido_com_parecer(Vistoria.Parecer.FAVORAVEL)
        nova = services.agendar_vistoria(pedido, factories.criar_voluntario(), factories.amanha())
        services.registrar_parecer(nova, Vistoria.Parecer.DESFAVORAVEL, "mudou de situação")
        with self.assertRaises(services.RecusaError):
            services.aprovar_pedido(pedido)
        self.assertPedidoIntacto(pedido)

    def test_aprovar_recusa_pedido_que_nao_aguarda(self):
        pedido = factories.criar_pedido_aprovado()
        with self.assertRaisesMessage(services.RecusaError, services.MSG_PEDIDO_NAO_AGUARDA):
            services.aprovar_pedido(pedido)


class NegarEConcluirTest(TestCase):
    def test_negar_libera_o_animal_mesmo_sem_vistoria(self):
        pedido = factories.criar_pedido()
        services.negar_pedido(pedido)
        pedido.refresh_from_db()
        self.assertEqual(pedido.status, Pedido.Status.NEGADO)
        self.assertIsNotNone(pedido.decidido_em)
        self.assertEqual(pedido.animal.status, Animal.Status.DISPONIVEL)

    def test_negar_recusa_pedido_que_nao_aguarda(self):
        pedido = factories.criar_pedido_aprovado()
        with self.assertRaisesMessage(services.RecusaError, services.MSG_PEDIDO_NAO_AGUARDA):
            services.negar_pedido(pedido)

    def test_concluir_adocao(self):
        pedido = factories.criar_pedido_aprovado()
        services.concluir_adocao(pedido)
        pedido.refresh_from_db()
        animal = pedido.animal
        self.assertEqual(pedido.status, Pedido.Status.CONCLUIDO)
        self.assertIsNotNone(pedido.concluido_em)
        self.assertEqual(animal.status, Animal.Status.ADOTADO)
        self.assertEqual(animal.tutor, pedido.adotante)

    def test_concluir_recusa_pedido_nao_aprovado(self):
        pedido = factories.criar_pedido()
        with self.assertRaisesMessage(services.RecusaError, services.MSG_PEDIDO_NAO_APROVADO):
            services.concluir_adocao(pedido)
        pedido.animal.refresh_from_db()
        self.assertEqual(pedido.animal.status, Animal.Status.EM_PROCESSO)
        self.assertIsNone(pedido.animal.tutor)
