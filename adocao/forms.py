from django import forms
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth.models import Group
from django.db import transaction

from . import papeis
from .models import Adotante, Animal, Vistoria


class AnimalForm(forms.ModelForm):
    class Meta:
        model = Animal
        fields = ["nome", "especie", "porte", "idade_meses", "saude"]


class FiltroAnimaisForm(forms.Form):
    especie = forms.ChoiceField(required=False, choices=[("", "Todas")] + Animal.Especie.choices)
    porte = forms.ChoiceField(required=False, choices=[("", "Todos")] + Animal.Porte.choices)


class AgendarVistoriaForm(forms.Form):
    agendada_para = forms.DateTimeField(
        input_formats=["%Y-%m-%dT%H:%M", "%Y-%m-%dT%H:%M:%S"],
        widget=forms.DateTimeInput(attrs={"type": "datetime-local"}, format="%Y-%m-%dT%H:%M"),
    )


class ParecerForm(forms.Form):
    parecer = forms.ChoiceField(choices=Vistoria.Parecer.choices)
    observacoes = forms.CharField(required=False, widget=forms.Textarea)


class BloqueioForm(forms.Form):
    motivo = forms.CharField(widget=forms.Textarea)


class PeriodoForm(forms.Form):
    inicio = forms.DateField(
        label="Início",
        input_formats=["%Y-%m-%d"],
        widget=forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"),
    )
    fim = forms.DateField(
        label="Fim",
        input_formats=["%Y-%m-%d"],
        widget=forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"),
    )


class CadastroAdotanteForm(UserCreationForm):
    first_name = forms.CharField(label="Nome", max_length=150)
    telefone = forms.CharField(max_length=20, required=False)

    class Meta(UserCreationForm.Meta):
        fields = ("username", "first_name")

    @transaction.atomic
    def save(self, commit=True):
        user = super().save(commit=True)
        grupo, _ = Group.objects.get_or_create(name=papeis.ADOTANTE)
        user.groups.add(grupo)
        Adotante.objects.create(user=user, telefone=self.cleaned_data["telefone"])
        return user
