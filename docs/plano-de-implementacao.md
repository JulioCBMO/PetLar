# Plano de implementação — PetLar

Gerado com assistente de IA antes de codificar; vale o que foi usado de fato.

## Decisões
- Front-end com **templates Django** (um serviço no compose, menos risco no `docker compose up`).
- SQLite.
- Regras de negócio concentradas em `adocao/services.py`; views só chamam services e traduzem `RecusaError` em mensagem.
- Papéis = grupos Django (Adotante, Voluntário, Coordenador), criados por data migration.
- Parecer que vale para aprovar = o **mais recente** registrado.
- Bloquear adotante encerra (nega) seus pedidos em andamento e libera os animais.
- Restrição no banco (índice único parcial) impede dois pedidos em andamento para o mesmo animal.

## Etapas
1. Esteira + scaffold + domínio + testes unitários (3 recusas) ← feito
2. Views/templates por papel + permissões + testes de integração ← feito
3. Comando `carregar_dados_iniciais` (3 papéis, volume, cenário das recusas) + README ← feito
4. Relatório (US-10) na tela, README, PROMPTS, ensaio da demo
