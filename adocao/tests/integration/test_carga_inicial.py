"""A carga de dados iniciais precisa permitir validar tudo, inclusive as 3 recusas."""

from datetime import timedelta
from io import StringIO

from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from adocao import papeis, services
from adocao.management.commands.carregar_dados_iniciais import SENHA_PADRAO
from adocao.models import Adotante, Animal, Pedido


class CargaInicialTest(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("carregar_dados_iniciais", stdout=StringIO())

    def adotante(self, username):
        return Adotante.objects.get(user__username=username)

    def animal(self, nome):
        return Animal.objects.get(nome=nome)

    def test_ha_uma_conta_que_loga_para_cada_papel(self):
        for username in ("coordenador", "voluntario", "ana"):
            with self.subTest(username=username):
                self.assertTrue(self.client.login(username=username, password=SENHA_PADRAO))
                self.client.logout()

    def test_contas_tem_o_papel_certo(self):
        from django.contrib.auth import get_user_model

        User = get_user_model()
        self.assertTrue(
            papeis.tem_papel(User.objects.get(username="coordenador"), papeis.COORDENADOR)
        )
        self.assertTrue(
            papeis.tem_papel(User.objects.get(username="voluntario"), papeis.VOLUNTARIO)
        )
        self.assertTrue(papeis.tem_papel(User.objects.get(username="ana"), papeis.ADOTANTE))

    def test_volume_suficiente_para_listagem_filtro_e_relatorio(self):
        disponiveis = Animal.objects.filter(status=Animal.Status.DISPONIVEL)
        self.assertGreaterEqual(disponiveis.count(), 15)
        for especie in ("cao", "gato", "outro"):
            self.assertTrue(disponiveis.filter(especie=especie).exists())
        for porte in ("pequeno", "medio", "grande"):
            self.assertTrue(disponiveis.filter(porte=porte).exists())

        hoje = timezone.localdate()
        relatorio = services.adocoes_concluidas_por_especie(hoje - timedelta(days=60), hoje)
        self.assertEqual(set(relatorio), {"cao", "gato", "outro"})

    def test_listagem_mostra_animais_para_a_adotante_de_demo(self):
        self.client.login(username="ana", password=SENHA_PADRAO)
        resp = self.client.get(reverse("animal_lista"), {"especie": "gato"})
        self.assertContains(resp, "Mingau")

    # ---- cenário das 3 recusas ----
    def test_r1_thor_tem_processo_em_andamento(self):
        self.assertEqual(self.animal("Thor").status, Animal.Status.EM_PROCESSO)
        with self.assertRaisesMessage(services.RecusaError, services.MSG_ANIMAL_EM_PROCESSO):
            services.solicitar_adocao(self.animal("Thor"), self.adotante("ana"))

    def test_r1_luna_ja_foi_adotada(self):
        self.assertEqual(self.animal("Luna").status, Animal.Status.ADOTADO)
        with self.assertRaisesMessage(services.RecusaError, services.MSG_ANIMAL_ADOTADO):
            services.solicitar_adocao(self.animal("Luna"), self.adotante("ana"))

    def test_r2_pedidos_que_nao_podem_ser_aprovados(self):
        for nome in ("Mel", "Bidu"):  # sem vistoria / parecer desfavorável
            with self.subTest(animal=nome):
                pedido = Pedido.objects.get(animal__nome=nome)
                with self.assertRaises(services.RecusaError):
                    services.aprovar_pedido(pedido)

    def test_r2_nina_pode_ser_aprovada_e_pipoca_concluida(self):
        services.aprovar_pedido(Pedido.objects.get(animal__nome="Nina"))
        pipoca = Pedido.objects.get(animal__nome="Pipoca")
        self.assertEqual(pipoca.status, Pedido.Status.APROVADO)
        services.concluir_adocao(pipoca)

    def test_r3_diego_esta_bloqueado(self):
        self.assertTrue(self.adotante("diego").bloqueado)
        with self.assertRaisesMessage(services.RecusaError, services.MSG_ADOTANTE_BLOQUEADO):
            services.solicitar_adocao(self.animal("Bob"), self.adotante("diego"))

    def test_ana_comeca_sem_pedidos(self):
        self.assertFalse(Pedido.objects.filter(adotante=self.adotante("ana")).exists())


class CargaIdempotenteTest(TestCase):
    def test_segunda_execucao_nao_duplica_nada(self):
        call_command("carregar_dados_iniciais", stdout=StringIO())
        animais, pedidos = Animal.objects.count(), Pedido.objects.count()

        saida = StringIO()
        call_command("carregar_dados_iniciais", stdout=saida)

        self.assertIn("já carregados", saida.getvalue())
        self.assertEqual(Animal.objects.count(), animais)
        self.assertEqual(Pedido.objects.count(), pedidos)
