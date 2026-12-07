# PetLar — instruções para o assistente

Sistema de adoção de animais de uma ONG (trabalho final de RAD, IFPB). Garante que ninguém adote sem passar pela vistoria.

## Papéis
- **Adotante**: consulta animais, solicita adoção, acompanha os próprios pedidos.
- **Voluntário**: agenda vistorias e registra o parecer.
- **Coordenador**: cadastra animais, aprova/nega pedidos, conclui adoções, bloqueia adotantes, vê relatórios.

## As três recusas (nunca podem ser violadas)
1. Solicitar adoção de animal que já tem processo em andamento ou já foi adotado → recusada.
2. Aprovar pedido sem vistoria com parecer favorável → recusada.
3. Qualquer solicitação de adotante bloqueado → recusada.

Cada recusa tem teste do caminho feliz **e** do recusado, em unitário e integração (e pela API, se existir), conferindo também o estado do banco.

## Stack e comandos
- Django >= 5.2 LTS, Python >= 3.12. Gerenciador: **uv** (nunca `pip install` direto, nunca `requirements.txt` manual).
- Sincronizar: `uv sync`
- Testes (runner do Django, **sem pytest**): `uv run manage.py test` e `uv run manage.py test --shuffle`
- Cobertura (mínimo 95%): `uv run coverage run manage.py test && uv run coverage report`
- Esteira completa: `pre-commit run --all-files`
- Subir tudo: `docker compose up` (http://localhost:8000)

## Convenções
- **Regras de negócio ficam no domínio** (métodos de model / `services.py`), nunca só na view ou no serializer. Views e API chamam a mesma regra.
- Testes separados: `tests/unit/` e `tests/integration/`. Nenhum teste usa o banco de desenvolvimento. Nenhum teste é pulado.
- Mensagens de erro ao usuário em português, claras e específicas.
- Commits em **Conventional Commits** (feat, fix, docs, style, refactor, perf, test, build, ci, chore, revert), mensagem em português.
- Commits são assinados por quem os fez. Não alterar autoria.
- Não ignorar no `.gitignore`: `CLAUDE.md`, `.claude/`, `docs/`, `PROMPTS.md`.
- Nunca colocar chaves, tokens ou senhas em arquivos versionados; usar `.env.example`.

## Fluxo de trabalho
1. Ler a história de usuário e o critério de aceitação.
2. Escrever/ajustar o teste primeiro quando for uma regra de recusa.
3. Implementar no domínio, depois expor em view/API.
4. Rodar testes + cobertura + `pre-commit run --all-files` antes de commitar.
5. Registrar em `PROMPTS.md` os prompts que geraram código que ficou, com a linha **Resultado** (aceito como veio / aceito com ajustes / descartado).
6. Planos e specs gerados vão para `docs/`.

## Dados iniciais
Comando `uv run manage.py carregar_dados_iniciais` (idempotente, chamado pelo `docker-entrypoint.sh`; senha das contas: `petlar123`): uma conta por papel, animais em vários estados (disponível, em processo, adotado), pedidos sem vistoria / com parecer desfavorável / favorável, e um adotante bloqueado, para reproduzir as 3 recusas ao vivo.
