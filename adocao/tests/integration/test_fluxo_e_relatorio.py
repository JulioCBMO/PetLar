"""US-04 a US-08 e US-10: o fluxo completo e o relatório."""

from datetime import timedelta

from django.urls import reverse
from django.utils import timezone

from adocao import services
from adocao.models import Animal, Pedido, Vistoria
from adocao.tests import factories
from adocao.tests.integration.base import IntegracaoTestCase


class FluxoCompletoTest(IntegracaoTestCase):
    def test_da_solicitacao_a_entrega_do_animal(self):
        animal = factories.criar_animal(nome="Mel")

        # US-03: adotante solicita
        c = self.entrar(self.adotante.user)
        c.post(reverse("animal_solicitar", args=[animal.pk]))
        pedido = Pedido.objects.get()

        # US-08: adotante acompanha
        resp = c.get(reverse("meus_pedidos"))
        self.assertContains(resp, "Aguardando vistoria")

        # US-04: voluntário agenda
        c = self.entrar(self.voluntario)
        self.assertContains(c.get(reverse("pedido_lista")), "Mel")
        resp = c.post(
            reverse("vistoria_agendar", args=[pedido.pk]),
            {"agendada_para": "2030-01-10T10:30"},
            follow=True,
        )
        self.assertContains(resp, "Vistoria agendada.")
        vistoria = pedido.vistorias.get()
        self.assertEqual(vistoria.voluntario, self.voluntario)

        # US-05: voluntário registra parecer
        resp = c.post(
            reverse("vistoria_parecer", args=[vistoria.pk]),
            {"parecer": "favoravel", "observacoes": "Casa segura, com quintal"},
            follow=True,
        )
        self.assertContains(resp, "Parecer registrado.")
        self.assertContains(resp, "Casa segura, com quintal")

        # US-06: coordenador aprova
        c = self.entrar(self.coordenador)
        resp = c.post(reverse("pedido_aprovar", args=[pedido.pk]), follow=True)
        self.assertContains(resp, "Pedido aprovado.")
        self.assertContains(
            self.entrar(self.adotante.user).get(reverse("meus_pedidos")), "Aprovado"
        )

        # US-07: coordenador conclui
        c = self.entrar(self.coordenador)
        resp = c.post(reverse("pedido_concluir", args=[pedido.pk]), follow=True)
        self.assertContains(resp, "Adoção concluída")
        animal.refresh_from_db()
        self.assertEqual(animal.status, Animal.Status.ADOTADO)
        self.assertEqual(animal.tutor, self.adotante)

        # sai da lista de disponíveis
        resp = self.entrar(self.adotante.user).get(reverse("animal_lista"))
        self.assertNotContains(resp, "Mel")
        self.assertContains(self.client.get(reverse("meus_pedidos")), "Concluído")


class TelasDeVistoriaTest(IntegracaoTestCase):
    def test_detalhe_mostra_formularios_por_papel(self):
        pedido = factories.criar_pedido()
        services.agendar_vistoria(pedido, self.voluntario, factories.amanha())
        url = reverse("pedido_detalhe", args=[pedido.pk])

        resp = self.entrar(self.voluntario).get(url)
        self.assertContains(resp, "Registrar parecer")
        self.assertContains(resp, "Agendar")
        self.assertNotContains(resp, reverse("pedido_aprovar", args=[pedido.pk]))

        resp = self.entrar(self.coordenador).get(url)
        self.assertContains(resp, reverse("pedido_aprovar", args=[pedido.pk]))
        self.assertNotContains(resp, "Registrar parecer")

    def test_detalhe_mostra_parecer_e_botao_de_concluir(self):
        pedido = factories.criar_pedido_aprovado()
        resp = self.entrar(self.coordenador).get(reverse("pedido_detalhe", args=[pedido.pk]))
        self.assertContains(resp, "Favorável")
        self.assertContains(resp, reverse("pedido_concluir", args=[pedido.pk]))

    def test_detalhe_sem_vistoria_e_pedido_inexistente(self):
        pedido = factories.criar_pedido()
        c = self.entrar(self.voluntario)
        self.assertContains(c.get(reverse("pedido_detalhe", args=[pedido.pk])), "Nenhuma vistoria")
        self.assertEqual(c.get(reverse("pedido_detalhe", args=[9999])).status_code, 404)

    def test_lista_de_pedidos_vazia(self):
        resp = self.entrar(self.coordenador).get(reverse("pedido_lista"))
        self.assertContains(resp, "Nenhum pedido registrado")

    def test_meus_pedidos_vazio(self):
        resp = self.entrar(self.adotante.user).get(reverse("meus_pedidos"))
        self.assertContains(resp, "ainda não fez nenhum pedido")

    def test_agendar_data_invalida(self):
        pedido = factories.criar_pedido()
        c = self.entrar(self.voluntario)
        resp = c.post(
            reverse("vistoria_agendar", args=[pedido.pk]), {"agendada_para": "ontem"}, follow=True
        )
        self.assertContains(resp, "Informe uma data e hora válidas")
        self.assertEqual(Vistoria.objects.count(), 0)

    def test_agendar_em_pedido_negado_e_recusado(self):
        pedido = factories.criar_pedido()
        services.negar_pedido(pedido)
        c = self.entrar(self.voluntario)
        resp = c.post(
            reverse("vistoria_agendar", args=[pedido.pk]),
            {"agendada_para": "2030-01-10T10:30"},
            follow=True,
        )
        self.assertContains(resp, services.MSG_PEDIDO_NAO_AGUARDA)
        self.assertEqual(Vistoria.objects.count(), 0)

    def test_parecer_invalido_nao_grava(self):
        pedido = factories.criar_pedido()
        vistoria = services.agendar_vistoria(pedido, self.voluntario, factories.amanha())
        c = self.entrar(self.voluntario)
        resp = c.post(
            reverse("vistoria_parecer", args=[vistoria.pk]), {"parecer": "talvez"}, follow=True
        )
        self.assertContains(resp, "Escolha o parecer")
        vistoria.refresh_from_db()
        self.assertFalse(vistoria.tem_parecer)

    def test_parecer_em_pedido_ja_negado_e_recusado(self):
        pedido = factories.criar_pedido()
        vistoria = services.agendar_vistoria(pedido, self.voluntario, factories.amanha())
        services.negar_pedido(pedido)
        c = self.entrar(self.voluntario)
        resp = c.post(
            reverse("vistoria_parecer", args=[vistoria.pk]), {"parecer": "favoravel"}, follow=True
        )
        self.assertContains(resp, services.MSG_PEDIDO_NAO_AGUARDA)
        vistoria.refresh_from_db()
        self.assertFalse(vistoria.tem_parecer)

    def test_concluir_pedido_nao_aprovado_e_recusado(self):
        pedido = factories.criar_pedido()
        c = self.entrar(self.coordenador)
        resp = c.post(reverse("pedido_concluir", args=[pedido.pk]), follow=True)
        self.assertContains(resp, services.MSG_PEDIDO_NAO_APROVADO)
        pedido.refresh_from_db()
        self.assertEqual(pedido.status, Pedido.Status.AGUARDANDO_VISTORIA)


class AdotantesERelatorioTest(IntegracaoTestCase):
    def test_lista_de_adotantes_mostra_bloqueio(self):
        factories.criar_adotante(bloqueado=True)
        resp = self.entrar(self.coordenador).get(reverse("adotante_lista"))
        self.assertContains(resp, "Bloqueado")
        self.assertContains(resp, "Ativo")

    def test_bloquear_encerra_pedidos_em_andamento(self):
        pedido = factories.criar_pedido(adotante=self.adotante)
        c = self.entrar(self.coordenador)
        c.post(reverse("adotante_bloquear", args=[self.adotante.pk]), {"motivo": "maus-tratos"})
        pedido.refresh_from_db()
        self.assertEqual(pedido.status, Pedido.Status.NEGADO)
        self.assertEqual(pedido.animal.status, Animal.Status.DISPONIVEL)

    def _concluir(self, especie):
        pedido = factories.criar_pedido(animal=factories.criar_animal(especie=especie))
        Pedido.objects.filter(pk=pedido.pk).update(status=Pedido.Status.APROVADO)
        services.concluir_adocao(Pedido.objects.get(pk=pedido.pk))

    def test_relatorio_por_especie_no_periodo(self):
        for especie in ("cao", "cao", "gato"):
            self._concluir(especie)
        hoje = timezone.localdate()
        c = self.entrar(self.coordenador)
        resp = c.get(
            reverse("relatorio_adocoes"),
            {"inicio": (hoje - timedelta(days=1)).isoformat(), "fim": hoje.isoformat()},
        )
        self.assertEqual(sorted(resp.context["linhas"]), [("Cão", 2), ("Gato", 1)])
        self.assertEqual(resp.context["total"], 3)
        self.assertContains(resp, "Total")

    def test_relatorio_sem_adocoes_no_periodo(self):
        hoje = timezone.localdate().isoformat()
        resp = self.entrar(self.coordenador).get(
            reverse("relatorio_adocoes"), {"inicio": hoje, "fim": hoje}
        )
        self.assertContains(resp, "Nenhuma adoção concluída no período")

    def test_relatorio_sem_parametros_mostra_apenas_o_formulario(self):
        resp = self.entrar(self.coordenador).get(reverse("relatorio_adocoes"))
        self.assertEqual(resp.status_code, 200)
        self.assertIsNone(resp.context["linhas"])

    def test_relatorio_periodo_invertido_mostra_recusa(self):
        resp = self.entrar(self.coordenador).get(
            reverse("relatorio_adocoes"), {"inicio": "2030-02-01", "fim": "2030-01-01"}
        )
        self.assertContains(resp, services.MSG_PERIODO_INVALIDO)
        self.assertIsNone(resp.context["linhas"])
