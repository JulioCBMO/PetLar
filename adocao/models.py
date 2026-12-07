from django.conf import settings
from django.db import models
from django.db.models import Q


class Adotante(models.Model):
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="adotante"
    )
    telefone = models.CharField(max_length=20, blank=True)
    bloqueado = models.BooleanField(default=False)
    motivo_bloqueio = models.TextField(blank=True)
    bloqueado_em = models.DateTimeField(null=True, blank=True)

    def __str__(self):
        return self.user.get_full_name() or self.user.get_username()


class Animal(models.Model):
    class Especie(models.TextChoices):
        CAO = "cao", "Cão"
        GATO = "gato", "Gato"
        OUTRO = "outro", "Outro"

    class Porte(models.TextChoices):
        PEQUENO = "pequeno", "Pequeno"
        MEDIO = "medio", "Médio"
        GRANDE = "grande", "Grande"

    class Status(models.TextChoices):
        DISPONIVEL = "disponivel", "Disponível"
        EM_PROCESSO = "em_processo", "Em processo de adoção"
        ADOTADO = "adotado", "Adotado"

    nome = models.CharField(max_length=100)
    especie = models.CharField(max_length=10, choices=Especie.choices)
    porte = models.CharField(max_length=10, choices=Porte.choices)
    idade_meses = models.PositiveIntegerField(help_text="Idade em meses")
    saude = models.TextField("situação de saúde")
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.DISPONIVEL)
    tutor = models.ForeignKey(
        Adotante,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="animais_adotados",
    )
    cadastrado_em = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["nome"]

    def __str__(self):
        return self.nome

    @property
    def disponivel(self):
        return self.status == self.Status.DISPONIVEL


class Pedido(models.Model):
    class Status(models.TextChoices):
        AGUARDANDO_VISTORIA = "aguardando_vistoria", "Aguardando vistoria"
        APROVADO = "aprovado", "Aprovado"
        NEGADO = "negado", "Negado"
        CONCLUIDO = "concluido", "Concluído"

    animal = models.ForeignKey(Animal, on_delete=models.PROTECT, related_name="pedidos")
    adotante = models.ForeignKey(Adotante, on_delete=models.PROTECT, related_name="pedidos")
    status = models.CharField(
        max_length=20, choices=Status.choices, default=Status.AGUARDANDO_VISTORIA
    )
    criado_em = models.DateTimeField(auto_now_add=True)
    decidido_em = models.DateTimeField(null=True, blank=True)
    concluido_em = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-criado_em", "-id"]
        constraints = [
            # Rede de segurança no banco para a recusa R1: nunca dois pedidos
            # em andamento para o mesmo animal.
            models.UniqueConstraint(
                fields=["animal"],
                condition=Q(status__in=["aguardando_vistoria", "aprovado"]),
                name="um_pedido_em_andamento_por_animal",
            )
        ]

    def __str__(self):
        return f"Pedido #{self.pk}: {self.adotante} → {self.animal}"

    @property
    def em_andamento(self):
        return self.status in (self.Status.AGUARDANDO_VISTORIA, self.Status.APROVADO)


class Vistoria(models.Model):
    class Parecer(models.TextChoices):
        FAVORAVEL = "favoravel", "Favorável"
        DESFAVORAVEL = "desfavoravel", "Desfavorável"

    pedido = models.ForeignKey(Pedido, on_delete=models.CASCADE, related_name="vistorias")
    voluntario = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="vistorias"
    )
    agendada_para = models.DateTimeField()
    parecer = models.CharField(max_length=12, choices=Parecer.choices, blank=True)
    observacoes = models.TextField(blank=True)
    registrado_em = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["agendada_para", "id"]

    def __str__(self):
        return f"Vistoria #{self.pk} do pedido #{self.pedido_id}"

    @property
    def tem_parecer(self):
        return bool(self.parecer)
