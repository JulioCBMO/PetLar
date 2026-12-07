from django.contrib import admin

from .models import Adotante, Animal, Pedido, Vistoria

admin.site.register(Adotante)
admin.site.register(Animal)
admin.site.register(Pedido)
admin.site.register(Vistoria)
