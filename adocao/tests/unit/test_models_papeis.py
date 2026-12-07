from django.contrib.auth.models import AnonymousUser
from django.test import TestCase

from adocao import papeis
from adocao.models import Animal, Pedido, Vistoria
from adocao.tests import factories


class ModelsTest(TestCase):
    def test_animal_str_e_disponivel(self):
        animal = factories.criar_animal(nome="Rex")
        self.assertEqual(str(animal), "Rex")
        self.assertTrue(animal.disponivel)
        animal.status = Animal.Status.ADOTADO
        self.assertFalse(animal.disponivel)

    def test_adotante_str_usa_nome_ou_username(self):
        adotante = factories.criar_adotante(username="maria")
        self.assertEqual(str(adotante), adotante.user.first_name)
        adotante.user.first_name = ""
        self.assertEqual(str(adotante), "maria")

    def test_pedido_str_e_em_andamento(self):
        pedido = factories.criar_pedido()
        self.assertIn(f"Pedido #{pedido.pk}", str(pedido))
        self.assertTrue(pedido.em_andamento)
        pedido.status = Pedido.Status.NEGADO
        self.assertFalse(pedido.em_andamento)

    def test_vistoria_str_e_tem_parecer(self):
        pedido = factories.criar_pedido()
        vistoria = Vistoria.objects.create(
            pedido=pedido, voluntario=factories.criar_voluntario(), agendada_para=factories.amanha()
        )
        self.assertIn(f"pedido #{pedido.pk}", str(vistoria))
        self.assertFalse(vistoria.tem_parecer)
        vistoria.parecer = Vistoria.Parecer.FAVORAVEL
        self.assertTrue(vistoria.tem_parecer)


class PapeisTest(TestCase):
    def test_grupos_existem_por_migration(self):
        from django.contrib.auth.models import Group

        nomes = set(Group.objects.values_list("name", flat=True))
        self.assertTrue(set(papeis.TODOS) <= nomes)

    def test_tem_papel(self):
        coord = factories.criar_coordenador()
        self.assertTrue(papeis.tem_papel(coord, papeis.COORDENADOR))
        self.assertFalse(papeis.tem_papel(coord, papeis.VOLUNTARIO))

    def test_anonimo_nao_tem_papel(self):
        self.assertFalse(papeis.tem_papel(AnonymousUser(), papeis.ADOTANTE))
