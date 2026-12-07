from django.test import TestCase

from adocao.tests import factories


class IntegracaoTestCase(TestCase):
    """Cria um usuário de cada papel e permite entrar como qualquer um."""

    def setUp(self):
        self.adotante = factories.criar_adotante(username="ana")
        self.voluntario = factories.criar_voluntario(username="vera")
        self.coordenador = factories.criar_coordenador(username="carlos")

    def entrar(self, user):
        self.client.force_login(user)
        return self.client
