"""Controle de acesso: o que cada papel vê e pode fazer (resposta + estado do banco)."""

from django.urls import reverse

from adocao.models import Adotante, Animal, Pedido
from adocao.tests import factories
from adocao.tests.integration.base import IntegracaoTestCase


class AnonimoTest(IntegracaoTestCase):
    def test_paginas_protegidas_redirecionam_para_login(self):
        pedido = factories.criar_pedido()
        urls = [
            reverse("inicio"),
            reverse("animal_lista"),
            reverse("animal_criar"),
            reverse("meus_pedidos"),
            reverse("pedido_lista"),
            reverse("pedido_detalhe", args=[pedido.pk]),
            reverse("adotante_lista"),
            reverse("relatorio_adocoes"),
        ]
        for url in urls:
            with self.subTest(url=url):
                resp = self.client.get(url)
                self.assertEqual(resp.status_code, 302)
                self.assertTrue(resp.url.startswith(reverse("login")))

    def test_post_anonimo_nao_altera_o_banco(self):
        animal = factories.criar_animal()
        self.client.post(reverse("animal_solicitar", args=[animal.pk]))
        self.assertEqual(Pedido.objects.count(), 0)

    def test_login_e_logout(self):
        resp = self.client.post(
            reverse("login"), {"username": "ana", "password": factories.SENHA}, follow=True
        )
        self.assertContains(resp, "Olá, ")
        resp = self.client.post(reverse("logout"), follow=True)
        self.assertRedirects(resp, reverse("login"))


class MatrizDePermissoesTest(IntegracaoTestCase):
    """Cada papel recebe 403 nas telas dos outros papéis."""

    def test_adotante_nao_acessa_telas_de_voluntario_e_coordenador(self):
        c = self.entrar(self.adotante.user)
        pedido = factories.criar_pedido()
        for nome, args in [
            ("animal_criar", []),
            ("pedido_lista", []),
            ("pedido_detalhe", [pedido.pk]),
            ("adotante_lista", []),
            ("relatorio_adocoes", []),
        ]:
            with self.subTest(nome=nome):
                self.assertEqual(c.get(reverse(nome, args=args)).status_code, 403)

    def test_voluntario_nao_acessa_telas_exclusivas_do_coordenador_nem_do_adotante(self):
        c = self.entrar(self.voluntario)
        for nome in ["animal_criar", "adotante_lista", "relatorio_adocoes", "meus_pedidos"]:
            with self.subTest(nome=nome):
                self.assertEqual(c.get(reverse(nome)).status_code, 403)

    def test_coordenador_nao_acessa_meus_pedidos(self):
        c = self.entrar(self.coordenador)
        self.assertEqual(c.get(reverse("meus_pedidos")).status_code, 403)

    def test_acoes_post_proibidas_nao_alteram_o_banco(self):
        pedido = factories.criar_pedido()
        animal_livre = factories.criar_animal()
        alvo = factories.criar_adotante()

        # adotante tenta agir como coordenador/voluntário
        c = self.entrar(self.adotante.user)
        for nome in ["pedido_aprovar", "pedido_negar", "pedido_concluir", "vistoria_agendar"]:
            self.assertEqual(c.post(reverse(nome, args=[pedido.pk])).status_code, 403)
        self.assertEqual(c.post(reverse("adotante_bloquear", args=[alvo.pk])).status_code, 403)
        # coordenador/voluntário tentam solicitar adoção
        for user in (self.coordenador, self.voluntario):
            c = self.entrar(user)
            resp = c.post(reverse("animal_solicitar", args=[animal_livre.pk]))
            self.assertEqual(resp.status_code, 403)
        # coordenador tenta agendar vistoria (é do voluntário)
        c = self.entrar(self.coordenador)
        self.assertEqual(c.post(reverse("vistoria_agendar", args=[pedido.pk])).status_code, 403)

        pedido.refresh_from_db()
        alvo.refresh_from_db()
        animal_livre.refresh_from_db()
        self.assertEqual(pedido.status, Pedido.Status.AGUARDANDO_VISTORIA)
        self.assertFalse(alvo.bloqueado)
        self.assertEqual(animal_livre.status, Animal.Status.DISPONIVEL)
        self.assertEqual(Pedido.objects.count(), 1)
        self.assertEqual(pedido.vistorias.count(), 0)

    def test_get_em_rota_somente_post_retorna_405(self):
        c = self.entrar(self.adotante.user)
        animal = factories.criar_animal()
        self.assertEqual(c.get(reverse("animal_solicitar", args=[animal.pk])).status_code, 405)

    def test_usuario_do_grupo_adotante_sem_perfil_recebe_403(self):
        sem_perfil = factories.criar_usuario("Adotante")
        c = self.entrar(sem_perfil)
        self.assertEqual(c.get(reverse("meus_pedidos")).status_code, 403)
        animal = factories.criar_animal()
        self.assertEqual(c.post(reverse("animal_solicitar", args=[animal.pk])).status_code, 403)

    def test_adotante_so_ve_os_proprios_pedidos(self):
        meu = factories.criar_pedido(
            adotante=self.adotante, animal=factories.criar_animal(nome="Meu")
        )
        factories.criar_pedido(animal=factories.criar_animal(nome="DeOutro"))
        resp = self.entrar(self.adotante.user).get(reverse("meus_pedidos"))
        self.assertContains(resp, "Meu")
        self.assertNotContains(resp, "DeOutro")
        self.assertEqual(list(resp.context["pedidos"]), [meu])


class MenuPorPapelTest(IntegracaoTestCase):
    """Item 3 da apresentação: o que um papel vê e o outro não."""

    def _links(self, user):
        resp = self.entrar(user).get(reverse("inicio"))
        return {
            nome: reverse(nome).encode() in resp.content
            for nome in [
                "meus_pedidos",
                "pedido_lista",
                "animal_criar",
                "adotante_lista",
                "relatorio_adocoes",
            ]
        }

    def test_menu_do_adotante(self):
        self.assertEqual(
            self._links(self.adotante.user),
            {
                "meus_pedidos": True,
                "pedido_lista": False,
                "animal_criar": False,
                "adotante_lista": False,
                "relatorio_adocoes": False,
            },
        )

    def test_menu_do_voluntario(self):
        self.assertEqual(
            self._links(self.voluntario),
            {
                "meus_pedidos": False,
                "pedido_lista": True,
                "animal_criar": False,
                "adotante_lista": False,
                "relatorio_adocoes": False,
            },
        )

    def test_menu_do_coordenador(self):
        self.assertEqual(
            self._links(self.coordenador),
            {
                "meus_pedidos": False,
                "pedido_lista": True,
                "animal_criar": True,
                "adotante_lista": True,
                "relatorio_adocoes": True,
            },
        )


class CadastroTest(IntegracaoTestCase):
    def test_cadastro_cria_adotante_no_grupo_e_faz_login(self):
        resp = self.client.post(
            reverse("cadastro"),
            {
                "username": "novo",
                "first_name": "Novo Adotante",
                "telefone": "83 99999-0000",
                "password1": "Senh@Forte-9271x",
                "password2": "Senh@Forte-9271x",
            },
            follow=True,
        )
        self.assertContains(resp, "Cadastro realizado")
        adotante = Adotante.objects.get(user__username="novo")
        self.assertEqual(adotante.telefone, "83 99999-0000")
        self.assertTrue(adotante.user.groups.filter(name="Adotante").exists())
        self.assertFalse(adotante.bloqueado)

    def test_cadastro_invalido_nao_cria_nada(self):
        antes = Adotante.objects.count()
        resp = self.client.post(
            reverse("cadastro"),
            {"username": "x", "first_name": "", "password1": "a", "password2": "b"},
        )
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(Adotante.objects.count(), antes)

    def test_pagina_de_cadastro_abre(self):
        self.assertEqual(self.client.get(reverse("cadastro")).status_code, 200)
