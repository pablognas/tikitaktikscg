# Contexto técnico e funcional — Card Game v0.9

## 1. Identidade e base

Tiki-Taktiks Card Game: adaptação de cartas Adrenalyn para partidas locais de dois participantes, integrada a cadastro esportivo simplificado. Englaland (Clarendon FC, Stoneford AC, Westhaven FC, Northgate Samned FC) é o ambiente de playtest, não um elenco obrigatório. Não inventar dados de campanha, atributos, resultados, títulos ou árbitros oficiais. A base de produção nasce vazia.

A versão realmente disponível é `Tiki_Taktiks_Card_Game_v0_9_0_dev_12.zip`. Este documento foi preparado a partir da inspeção do ZIP, README, CHANGELOG e conversa de desenvolvimento. Não reconstruir a aplicação por descrições resumidas: extrair o pacote e preservar seu código.

## 2. Ambiente e arquitetura existentes

Python 3.10+, FastAPI, Pydantic v2, Uvicorn, SQLite, frontend HTML/CSS/JS nativo (sem Node.js em produção). `main.py` inicia a aplicação local em `127.0.0.1:8000`; `/` e `/ui` servem a UI, `/docs` Swagger, `/api-info` metadados. `TIKI_DB` seleciona outro banco; padrão `data/tiki.sqlite3`. `requirements.txt` contém fastapi, pydantic, uvicorn, httpx; Playwright e Chromium são opcionais para testes.

| Arquivo real | Responsabilidade |
|---|---|
| `tiki/api.py` | `create_app(db_path=None)`, fachada FastAPI; coordena transações, versões e integração |
| `tiki/editor.py` | Modelos/validações, equipes, jogadores, árbitros, escalação padrão, transferência e exclusão |
| `tiki/match_engine.py` | Máquina de estados independente da persistência e da interface |
| `tiki/store.py` | SQLite, `init`, `connect`, `transaction`, `one`, `all_data`, `dump`, `load`, `require`, `RuleError` |
| `tiki/report.py` | `sporting_events`, `initial_lineups`, `build`, `as_text` |
| `tiki/data_export.py` | `snapshot`, `sqlite_backup`, `download` |
| `tiki/data_import.py` | `TABLES`, `COLS`, `read_sqlite`, `parse`, `normalize`, `check_references`, `restore` |
| `web/index.html`, `web/app.js`, `web/style.css` | UI local, navegação por hash, mesa e editor |
| `tests/test_api.py`, `tests/test_*_ui.py` | Regressão, integração e navegador |
| `README.md`, `CHANGELOG.md`, `examples/` | Documentação, mudanças e súmulas geradas |

### Persistência verificada

- `teams(id TEXT PK,data TEXT)` e `referees(id TEXT PK,data TEXT)`.
- `players(id TEXT PK,team_id FK teams,data TEXT)`.
- `transfers(id INTEGER PK,player_id TEXT,from_team FK,to_team FK,data TEXT,created_at)`; sem FK para jogador vivo, para preservar histórico de excluídos.
- `matches(id TEXT PK,home FK teams,away FK teams,status TEXT,version INTEGER,data TEXT)`; estado completo em JSON. Estados `draft`, `playing`, `finished`, `cancelled`.
- `PRAGMA foreign_keys=ON`; escrita usa `BEGIN IMMEDIATE`; rollback automático em erro. A migração histórica das transferências deve ser preservada. Há índices por equipe e estado das partidas.

### API: pontos relevantes para v0.10

- `/teams` GET/POST; `/teams/{tid}` GET/PATCH (GET contém `roster`); `/teams/{tid}/default-lineup` PUT.
- `/players` GET/POST, `/players/{pid}` GET/PATCH/DELETE, `/players/{pid}/transfer` POST; `/transfers` GET. Filtros de equipe e free agents.
- `/referees` GET/POST; `/referees/{rid}` GET/PATCH.
- `/matches` GET/POST; `/matches/{mid}` GET/DELETE; `/matches/{mid}/prepare/{side}` PUT; `/start`, `/commands`, `/cancel` POST sob o mesmo prefixo; `/audit` GET apenas encerradas/canceladas; `/export?format=txt|json` GET.
- `/data/export?format=json|sqlite&scope=all|teams|players|referees|transfers|matches`; `/data/import?mode=merge|replace&preview=true|false&confirm=true|false` POST de corpo binário; `/data/backups/{name}` GET.

No código atual, `CreateMatch.competition` é texto opcional (`str|None`), não FK. Não inferir associação a uma edição pelo nome. No início, `game.new_match` constrói o estado e a API copia `competition`, `referee_id` e `team_names`. O fechamento ocorre em `command`: após `game.command`, se `status=='finished'`, grava condições físicas no cadastro e salva estado/version na mesma transação. É o ponto natural de integração com resultados oficiais no Commit 05. Manter a lógica esportiva fora do novo módulo. O DELETE de partida exige versão e estado finished/cancelled; não reverte efeitos físicos. Cancelamento não é resultado oficial.

`report.build` entrega `match_id`, `status`, `complete`, `competition`, `teams` (IDs e nomes), `score`, `official_score`, `lineups`, `events`, dados de prorrogação e `shootout` quando habilitados. `report.sporting_events` filtra revelações pré-jogo. Eventos `yellow_card`, `red_card`, `wo`, `full_time`, `shootout_*` permitem derivação; antes de usar, verificar campos reais de cada evento no motor e nas súmulas de exemplo. Não deduzir cartões a partir do elenco atual.

### Backups — cuidado crítico

JSON administrativo atual tem `schema_version: 1`, `api_version: '0.9.0-dev.12'`, `scope`, `administrative: true`, `data` com cinco categorias. O importador exige exatamente as categorias do escopo. SQLite é exportado com `sqlite3.backup`. O importador lê dados, valida e reinsere registros; não executa SQL recebido. Portanto, novas tabelas exigem atualização coordenada de **store + export + import + API + UI + testes**, inclusive ordem de FKs, compatibilidade de esquema e leitura de backups antigos. A política existente: preview sem efeitos, merge idempotente com conflito bloqueante, replace completo com confirmação e cópia do banco anterior em `data/backups/`. Limite 100 MiB. Nunca perder novas tabelas silenciosamente na restauração.

Súmula esportiva NÃO é backup administrativo. Backups podem revelar mãos, deck e escolhas secretas; manter uso local e separar relatórios públicos. Não há autenticação ou multiplayer em rede.

## 3. Funcionalidades a preservar

- Cadastro/edição de equipes, jogadores e árbitros; IDs estáveis; OVR inteiro não negativo, inclusive >300, ou desconhecido. Transferência para agente livre é distinta de exclusão definitiva. Exclusão preserva snapshots, histórico de transferências e súmulas; bloqueia atletas relacionados a partidas ativas.
- Escalação padrão separada da escalação temporária; sete a onze titulares com exatamente um goleiro; até cinco reservas conforme configuração. Ordenação visual GOL, DEF, MEI, ATA e nome, sem alterar ordem persistida; atributos impressos e ajustados; três listas dinâmicas, dropdown e drag-and-drop.
- Cartas de mão e deck embaralhado apenas no início; mão inicial de três cartas. Goleiro fora da mão. Visitante escolhe/revela atleta antes do mandante; depois visitante escolhe ação antes do mandante; ações ocultas até confirmação de ambos. Com posse, ATK/CTRL; sem posse, DEF/CTRL, inclusive goleiro ativo. Este último ponto foi motivo da reprovação da dev.10 e corrigido na dev.10.1.
- Duelos sem d20; atributos ajustados por Energia (-2/unidade), Lesão (-5/unidade), improvisação (-10 conforme função). Goleiro ativo de ofício tem redutor de linha, mas mantém defesa no gol; jogador de linha improvisado no gol tem -10 DEF ao defender finalização. Empate no duelo mantém posse e permite jogo brusco pelo defensor; não permite finalização sem vitória. Empate de chute contra DEF do goleiro é defesa. Preservar lógica do motor para d12, resistência, risco e desgaste.
- Compra antes de descartar, inclusive a carta comprada; não reembaralhar descartes. Respeitar desgaste obrigatório vigente, regras de expulsão, WO abaixo de sete e recomposição do gol. Não redefinir tais regras nesta issue.
- Pênalti: grid padrão 4×6; formatos legados 4×8 e 6×8; sorteio uniforme entre células originais de acerto do cobrador, depois conversão se necessária; gol se célula não coberta pelo goleiro. Goleiro atual também pode cobrar; mapas visíveis na preparação e seleção. Sem desgaste pelo pênalti; mapa desconhecido não equivale a mapa vazio. Conversão legada é interpretação operacional documentada.
- Tempo regulamentar: dez rodadas (5+5); minutos-base configuráveis, primeiro 0; revelação pré-jogo fora da súmula; escolhas no minuto-base, sequência de lance nos seguintes. Posse manual ou sorteio único persistido, segundo tempo manual ou oposto; intervalos permitem reorganizar a mão.
- Prorrogação opcional: quatro rodadas (2+2), sorteio único, posse oposta no segundo tempo extra, desgaste coletivo, sem gol de ouro ou substituições adicionais, continuidade das condições/zonas/cartões.
- Disputa opcional independentemente da prorrogação: cinco cobranças alternadas, encerramento antecipado, séries de desempate, rotação dos elegíveis em campo, equalização da equipe maior, goleiro elegível, placar de disputa separado. Sem repetir cobrador antes do ciclo; não soma gols ao placar da partida. Regras de playtest da dev.12, não regra geral de gestão.
- Mesa horizontal, menu recolhível persistido no navegador, Defesa ajustada sempre visível, tokens de Energia/Risco/Lesão, paginação de quatro cartas, seleção persistente entre páginas, súmula rolável independentemente, suporte a 1366×768 e 1920×1080 nos testes anteriores, fallback de rolagem em telas pequenas.
- Súmulas TXT/JSON e web: snapshots das escalações iniciais, não revelar ordem secreta do deck; histórico e exclusão administrativa com confirmação; retomar partidas e disputas sem repetir sorteios; importação/exportação completa e parcial.

## 4. Validação de referência e instalação

```bash
python -m venv .venv
# ativar ambiente (Windows ou Linux/macOS)
python -m pip install -r requirements.txt
python main.py
```

Testar em banco temporário, sem usar a campanha real. Na entrega dev.12 foram reportados 78 testes aprovados (69 API + 9 interface, execuções separadas). Conferir novamente; não usar esse total como resultado de testes novos. Comandos de referência:

```bash
python -m unittest discover -s tests -p 'test_api.py' -v
node --check web/app.js
# Opcional: python -m pip install playwright
# Instalar Chromium ou definir TIKI_CHROMIUM para executável disponível
python -m unittest discover -s tests -p 'test_shootout_ui.py' -v
```

Executar os demais `test_*_ui.py` individualmente se a suíte conjunta travar no encerramento de Chromium. Testes anteriores utilizam Playwright com ponte `TestClient` para a API real (HTTP direto bloqueado no ambiente); distinguir isso de instalação real no PC do usuário. Se dependências de UI ausentes, reportar skips. Verificar ZIP final e nunca afirmar aprovação de teste não realizado.
