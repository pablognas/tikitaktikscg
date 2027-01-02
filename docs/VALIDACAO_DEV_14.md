# Validação — v0.10.0-dev.14

Base original: `Tiki_Taktiks_Card_Game_v0_10_0_dev_13.zip`. Etapa `feat/contract-until-year`, aguardando playtest. Não é um commit Git criado em repositório.

## Escopo

Substituição de `contract_weeks` por `contract_until` (último ano de vigência inclusive, inteiro 1–9999 ou nulo). Cadastro, listagem, edição, homes e transferências atualizados. Não há conversão de semanas, calendário automático, efeitos financeiros ou mudança do motor. O usuário confirmou que os campos anteriores estão vazios em sua campanha. Eventuais valores antigos não nulos são descartados na migração do cadastro/transferência, sem inferir anos; backup anterior permite consultá-los. Snapshots de partidas não são reescritos. JSON esquema 12, leitura 1–12, mesma estrutura de tabelas SQLite.

## Execução de testes

- Baseline original: 155/155, `baseline.log`.
- Regressão API: 132/132, `regression-api.log`.
- Regressão interface: 23/23, `regression-ui.log`. Teste administrativo ampliado depois para verificar exibição no elenco, transferência e liberação; repetido com sucesso, `contract-ui.log` (um dos 23, não somado novamente).
- Novos testes API: 2/2, `new-api.log`.
- Total de testes distintos na dev.14: **157 aprovados, zero falhas, zero ignorados** (134 API + 23 interface). Testes antigos adaptados apenas para campo, valores e versão de esquema novos; demais verificações preservadas.
- `node --check web/app.js`: aprovado.
- Compatibilidade adicional: script `compatibility-dev13.py`, executado em base original e versão nova, log `compat.log`. Banco sintético com transferência, campos de semanas vazios, treinador-jogador e duelo em andamento; abertura direta, JSON e SQLite; preview sem mudanças, reimportação sem duplicação, reabertura idempotente, comparação de dados e snapshots e retomada real do duelo nos três caminhos. Novos testes incluem merge de backup sem ano preservando ano atual, replace legado sem inventar ano, rejeição de números inválidos e campo antigo na API, persistência e migração idempotente.
- `hashes.txt`: arquivos do motor, súmulas, história, estatísticas, competições, títulos, perfis, retrospectos e CSS idênticos à dev.13.

## Instalação / rollback

Encerre a dev.13 e copie o banco `data/tiki.sqlite3` (ou caminho `TIKI_DB`) para um backup separado. Extraia a dev.14 separadamente, copie o banco para a nova pasta e execute `python main.py`. Não misture arquivos de versões diferentes. Para rollback, restaure o backup anterior na dev.13; não reutilize banco migrado nessa versão. Testes usam dados sintéticos e navegador Chromium/Playwright com API real. O banco de campanha do usuário não foi acessado nem testado.
