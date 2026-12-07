"""As três recusas pela interface web: caminho que funciona e caminho recusado.

R1 (US-03) animal indisponível · R2 (US-06) aprovar sem vistoria favorável ·
R3 (US-09) adotante bloqueado. Cada teste confere a mensagem vista pelo usuário
e o estado do banco.
"""

from django.urls import reverse

from adocao import services
from adocao.models import Animal, Pedido, Vistoria
from adocao.tests import factories
from adocao.tests.integration.base import IntegracaoTestCase


class R1AnimalIndisponivelTest(IntegracaoTestCase):
    def solicitar(self, animal, user=None):
        c = self.entrar(user or self.adotante.user)
        return c.post(reverse("animal_solicitar", args=[animal.pk]), follow=True)

    def test_caminho_feliz(self):
        animal = factories.criar_animal()
        resp = self.solicitar(animal)
        self.assertContains(resp, "Pedido de adoção")
        self.assertRedirects(resp, reverse("meus_pedidos"))
        animal.refresh_from_db()
        self.assertEqual(animal.status, Animal.Status.EM_PROCESSO)
        self.assertEqual(Pedido.objects.filter(animal=animal).count(), 1)

    def test_recusa_animal_com_processo_em_andamento(self):
        animal = factories.criar_animal()
        factories.criar_pedido(animal=animal)

        resp = self.solicitar(animal)

        self.assertContains(resp, services.MSG_ANIMAL_EM_PROCESSO)
        self.assertEqual(Pedido.objects.filter(animal=animal).count(), 1)
        self.assertFalse(Pedido.objects.filter(adotante=self.adotante).exists())

    def test_recusa_animal_ja_adotado(self):
        animal = factories.criar_animal(status=Animal.Status.ADOTADO)

        resp = self.solicitar(animal)

        self.assertContains(resp, services.MSG_ANIMAL_ADOTADO)
        self.assertEqual(Pedido.objects.count(), 0)
        animal.refresh_from_db()
        self.assertEqual(animal.status, Animal.Status.ADOTADO)

    def test_animal_inexistente_retorna_404(self):
        c = self.entrar(self.adotante.user)
        self.assertEqual(c.post(reverse("animal_solicitar", args=[9999])).status_code, 404)


class R2AprovarSemVistoriaTest(IntegracaoTestCase):
    def aprovar(self, pedido):
        c = self.entrar(self.coordenador)
        return c.post(reverse("pedido_aprovar", args=[pedido.pk]), follow=True)

    def assertNaoAprovado(self, pedido):
        pedido.refresh_from_db()
        self.assertEqual(pedido.status, Pedido.Status.AGUARDANDO_VISTORIA)
        self.assertIsNone(pedido.decidido_em)

    def test_caminho_feliz_com_parecer_favoravel(self):
        pedido = factories.criar_pedido_com_parecer(Vistoria.Parecer.FAVORAVEL)
        resp = self.aprovar(pedido)
        self.assertContains(resp, "Pedido aprovado.")
        pedido.refresh_from_db()
        self.assertEqual(pedido.status, Pedido.Status.APROVADO)

    def test_recusa_sem_vistoria(self):
        pedido = factories.criar_pedido()
        resp = self.aprovar(pedido)
        self.assertContains(resp, services.MSG_SEM_VISTORIA_FAVORAVEL)
        self.assertNaoAprovado(pedido)

    def test_recusa_parecer_desfavoravel(self):
        pedido = factories.criar_pedido_com_parecer(Vistoria.Parecer.DESFAVORAVEL)
        resp = self.aprovar(pedido)
        self.assertContains(resp, services.MSG_SEM_VISTORIA_FAVORAVEL)
        self.assertNaoAprovado(pedido)

    def test_recusa_vistoria_sem_parecer(self):
        pedido = factories.criar_pedido()
        services.agendar_vistoria(pedido, self.voluntario, factories.amanha())
        resp = self.aprovar(pedido)
        self.assertContains(resp, services.MSG_SEM_VISTORIA_FAVORAVEL)
        self.assertNaoAprovado(pedido)

    def test_negar_continua_permitido_sem_vistoria(self):
        pedido = factories.criar_pedido()
        c = self.entrar(self.coordenador)
        resp = c.post(reverse("pedido_negar", args=[pedido.pk]), follow=True)
        self.assertContains(resp, "Pedido negado.")
        pedido.refresh_from_db()
        self.assertEqual(pedido.status, Pedido.Status.NEGADO)
        self.assertEqual(pedido.animal.status, Animal.Status.DISPONIVEL)


class R3AdotanteBloqueadoTest(IntegracaoTestCase):
    def test_coordenador_bloqueia_e_nova_solicitacao_e_recusada(self):
        animal = factories.criar_animal()
        c = self.entrar(self.coordenador)
        resp = c.post(
            reverse("adotante_bloquear", args=[self.adotante.pk]),
            {"motivo": "devolveu o animal"},
            follow=True,
        )
        self.assertContains(resp, "foi bloqueado")
        self.adotante.refresh_from_db()
        self.assertTrue(self.adotante.bloqueado)

        resp = self.entrar(self.adotante.user).post(
            reverse("animal_solicitar", args=[animal.pk]), follow=True
        )

        self.assertContains(resp, services.MSG_ADOTANTE_BLOQUEADO)
        self.assertEqual(Pedido.objects.count(), 0)
        animal.refresh_from_db()
        self.assertEqual(animal.status, Animal.Status.DISPONIVEL)

    def test_adotante_nao_bloqueado_solicita_normalmente(self):
        animal = factories.criar_animal()
        resp = self.entrar(self.adotante.user).post(
            reverse("animal_solicitar", args=[animal.pk]), follow=True
        )
        self.assertContains(resp, "Pedido de adoção")
        self.assertEqual(Pedido.objects.count(), 1)

    def test_bloquear_sem_motivo_e_rejeitado(self):
        c = self.entrar(self.coordenador)
        resp = c.post(reverse("adotante_bloquear", args=[self.adotante.pk]), {}, follow=True)
        self.assertContains(resp, "Informe o motivo")
        self.adotante.refresh_from_db()
        self.assertFalse(self.adotante.bloqueado)

    def test_bloquear_duas_vezes_mostra_recusa(self):
        c = self.entrar(self.coordenador)
        url = reverse("adotante_bloquear", args=[self.adotante.pk])
        c.post(url, {"motivo": "x"})
        resp = c.post(url, {"motivo": "y"}, follow=True)
        self.assertContains(resp, services.MSG_ADOTANTE_JA_BLOQUEADO)
        self.adotante.refresh_from_db()
        self.assertEqual(self.adotante.motivo_bloqueio, "x")
