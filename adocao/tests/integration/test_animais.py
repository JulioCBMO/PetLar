"""US-01 (cadastrar) e US-02 (consultar com filtros)."""

from django.urls import reverse

from adocao.models import Animal
from adocao.tests import factories
from adocao.tests.integration.base import IntegracaoTestCase


class CadastrarAnimalTest(IntegracaoTestCase):
    DADOS = {
        "nome": "Bidu",
        "especie": "cao",
        "porte": "pequeno",
        "idade_meses": 18,
        "saude": "Saudável, castrado",
    }

    def test_coordenador_cadastra_e_animal_aparece_para_adotante(self):
        c = self.entrar(self.coordenador)
        self.assertEqual(c.get(reverse("animal_criar")).status_code, 200)
        resp = c.post(reverse("animal_criar"), self.DADOS, follow=True)
        self.assertContains(resp, "Bidu foi cadastrado")

        animal = Animal.objects.get(nome="Bidu")
        self.assertEqual(animal.status, Animal.Status.DISPONIVEL)
        resp = self.entrar(self.adotante.user).get(reverse("animal_lista"))
        self.assertContains(resp, "Bidu")

    def test_cadastro_invalido_nao_cria_animal(self):
        c = self.entrar(self.coordenador)
        resp = c.post(reverse("animal_criar"), {**self.DADOS, "nome": ""})
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(Animal.objects.count(), 0)

    def test_adotante_nao_cadastra_animal(self):
        resp = self.entrar(self.adotante.user).post(reverse("animal_criar"), self.DADOS)
        self.assertEqual(resp.status_code, 403)
        self.assertEqual(Animal.objects.count(), 0)


class ConsultarAnimaisTest(IntegracaoTestCase):
    def setUp(self):
        super().setUp()
        factories.criar_animal(nome="CaoPequeno", especie="cao", porte="pequeno")
        factories.criar_animal(nome="CaoGrande", especie="cao", porte="grande")
        factories.criar_animal(nome="GatoPequeno", especie="gato", porte="pequeno")
        factories.criar_animal(nome="Reservado", status=Animal.Status.EM_PROCESSO)
        factories.criar_animal(nome="JaAdotado", status=Animal.Status.ADOTADO)
        self.c = self.entrar(self.adotante.user)

    def nomes(self, **filtros):
        resp = self.c.get(reverse("animal_lista"), filtros)
        self.assertEqual(resp.status_code, 200)
        return {a.nome for a in resp.context["animais"]}

    def test_sem_filtro_mostra_apenas_disponiveis(self):
        self.assertEqual(self.nomes(), {"CaoPequeno", "CaoGrande", "GatoPequeno"})

    def test_filtra_por_especie(self):
        self.assertEqual(self.nomes(especie="gato"), {"GatoPequeno"})

    def test_filtra_por_porte(self):
        self.assertEqual(self.nomes(porte="pequeno"), {"CaoPequeno", "GatoPequeno"})

    def test_filtra_por_especie_e_porte(self):
        self.assertEqual(self.nomes(especie="cao", porte="grande"), {"CaoGrande"})

    def test_filtro_invalido_e_ignorado(self):
        self.assertEqual(self.nomes(especie="dragao"), {"CaoPequeno", "CaoGrande", "GatoPequeno"})

    def test_sem_resultados_mostra_aviso(self):
        resp = self.c.get(reverse("animal_lista"), {"especie": "outro"})
        self.assertContains(resp, "Nenhum animal disponível")

    def test_so_adotante_ve_botao_de_adotar(self):
        resp = self.c.get(reverse("animal_lista"))
        self.assertContains(resp, "Quero adotar")
        resp = self.entrar(self.coordenador).get(reverse("animal_lista"))
        self.assertNotContains(resp, "Quero adotar")
