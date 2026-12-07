# 🐾 PetLar

PetLar organiza o processo de adoção de animais de uma ONG, do cadastro do animal até a entrega ao adotante, garantindo que ninguém adote sem passar pela vistoria.

## Grupo
| Nome completo | GitHub |
|---|---|
| Júlio César Batista de Medeiros Oliveira | [julioCBMO](https://github.com/julioCBMO) |

## Subir o sistema
```bash
docker compose up
```
| Parte | Porta |
|---|---|
| Sistema (Django, templates + SQLite) | http://localhost:8000 |

Nenhum passo manual: o contêiner aplica as migrations e carrega os dados iniciais sozinho. Nenhuma variável de ambiente é obrigatória (ver `.env.example`).

### Dados iniciais
Carregados automaticamente. Para rodar de novo (idempotente) sem o Docker:
```bash
uv run manage.py migrate && uv run manage.py carregar_dados_iniciais
```

## Contas de teste (senha de todas: `petlar123`)
| Papel | Usuário | Observação |
|---|---|---|
| Coordenador | `coordenador` | cadastra animais, decide pedidos, conclui adoções, bloqueia, relatório |
| Voluntário | `voluntario` | agenda vistorias e registra pareceres |
| Adotante | `ana` | **sem pedidos**: ideal para demonstrar as recusas |
| Adotante | `bruno`, `carla`, `eduarda`, `fabio`, `gabi`, `helena` | com pedidos em vários estados |
| Adotante bloqueado | `diego` | cenário da recusa R3 |

## Testes e cobertura
```bash
uv sync
uv run manage.py test               # suíte completa
uv run manage.py test --shuffle     # ordem aleatória
uv run coverage run manage.py test && uv run coverage report
```
Testes em `adocao/tests/unit/` (regras isoladas) e `adocao/tests/integration/` (URL → view → model → banco).

**Cobertura atual:** 100%

## As três recusas
Todas as regras ficam em `adocao/services.py` (usadas pelas telas), com restrição extra no banco para R1.

| # | História | Recusa | Onde está |
|---|---|---|---|
| R1 | US-03 | Solicitação recusada se o animal já tem processo em andamento ou já foi adotado | `services.solicitar_adocao` + `UniqueConstraint` em `Pedido` (`adocao/models.py`) |
| R2 | US-06 | Aprovação recusada se o pedido não tem vistoria com parecer favorável (vale o parecer mais recente) | `services.aprovar_pedido` / `services.ultimo_parecer` |
| R3 | US-09 | Qualquer solicitação de adotante bloqueado é recusada | `services.solicitar_adocao` (checa `bloqueado`) e `services.bloquear_adotante` |

### Como reproduzir ao vivo (com os dados iniciais)
- **R1:** entre como `ana`, em *Animais* tente adotar **Thor** (processo em andamento). Luna não aparece na lista (já adotada).
- **R2:** entre como `coordenador`, abra o pedido de **Mel** (sem vistoria) ou **Bidu** (parecer desfavorável) e clique em *Aprovar*. O pedido de **Nina** tem parecer favorável e pode ser aprovado.
- **R3:** entre como `diego` e tente adotar qualquer animal.

## Esteira de qualidade
- Hooks (`.pre-commit-config.yaml`): ruff (check + format), pip-audit, Conventional Commits, `django check`, `makemigrations --check`, cobertura ≥ 95%. Instalar: `pre-commit install --install-hooks`.
- **pip-audit:** exportamos o conjunto exato travado (`uv export --format requirements.txt`, num hook local que roda antes) e o `pip-audit` audita esse arquivo com `-r requirements-audit.txt`. Escolhemos esse caminho porque o `pip-audit` não lê o `uv.lock`; auditar só o `pyproject.toml` olharia faixas de versão, não o que o `uv sync` realmente instala.
- **Validação de commits no pipeline:** `pre-commit run --all-files` não roda o hook de `commit-msg`. O workflow (`.github/workflows/ci.yml`) tem um passo extra que lista os commits do push/PR com `git rev-list` e passa a mensagem de cada um (via `git log -1 --format=%B`) para o `conventional-pre-commit`.
- Pipeline: `.github/workflows/ci.yml` (a cada push e PR).

## Histórias
- Proposta aprovada: [proposta](https://docs.google.com/document/d/1f94hzepN7A0dW6HfXzF8DDGULFL8TI1fxjbXDk7_ypo/edit?tab=t.0)
- Histórias não implementadas: nenhuma.
- **Histórias para a demonstração (5):**
  1. **US-03** — adotante solicita adoção (e recusa R1 ao vivo com o Thor)
  2. **US-05** — voluntário registra o parecer da vistoria
  3. **US-06** — coordenador aprova/nega (e recusa R2 ao vivo com Mel ou Bidu)
  4. **US-07** — coordenador conclui a adoção e o animal sai da lista
  5. **US-09** — coordenador bloqueia adotante (e recusa R3 ao vivo)

## Uso de IA
`CLAUDE.md`, planos em `docs/` e prompts em `PROMPTS.md` estão versionados.
