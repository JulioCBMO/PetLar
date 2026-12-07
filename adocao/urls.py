from django.contrib.auth import views as auth_views
from django.urls import path

from . import views

urlpatterns = [
    path("", views.inicio, name="inicio"),
    path("entrar/", auth_views.LoginView.as_view(), name="login"),
    path("sair/", auth_views.LogoutView.as_view(), name="logout"),
    path("cadastro/", views.cadastro, name="cadastro"),
    path("animais/", views.animal_lista, name="animal_lista"),
    path("animais/novo/", views.animal_criar, name="animal_criar"),
    path("animais/<int:pk>/solicitar/", views.animal_solicitar, name="animal_solicitar"),
    path("meus-pedidos/", views.meus_pedidos, name="meus_pedidos"),
    path("pedidos/", views.pedido_lista, name="pedido_lista"),
    path("pedidos/<int:pk>/", views.pedido_detalhe, name="pedido_detalhe"),
    path("pedidos/<int:pk>/vistoria/", views.vistoria_agendar, name="vistoria_agendar"),
    path("vistorias/<int:pk>/parecer/", views.vistoria_parecer, name="vistoria_parecer"),
    path("pedidos/<int:pk>/aprovar/", views.pedido_aprovar, name="pedido_aprovar"),
    path("pedidos/<int:pk>/negar/", views.pedido_negar, name="pedido_negar"),
    path("pedidos/<int:pk>/concluir/", views.pedido_concluir, name="pedido_concluir"),
    path("adotantes/", views.adotante_lista, name="adotante_lista"),
    path("adotantes/<int:pk>/bloquear/", views.adotante_bloquear, name="adotante_bloquear"),
    path("relatorios/adocoes/", views.relatorio_adocoes, name="relatorio_adocoes"),
]
