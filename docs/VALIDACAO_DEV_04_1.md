# Validação — v0.10.0-dev.04.1

**Data:** 27/12/2026. **Escopo:** complemento solicitado pelo usuário ao Commit 04, cadastro de escalações históricas de titulares e reservas. Não é o Commit 05 nem um commit Git. Base exata `Tiki_Taktiks_Card_Game_v0_10_0_dev_04.zip`, SHA-256 `81ee02705a2b22e3735b2340012d88e828b5ca99477c2b3094264b073ec172da`. Dev.04.1 aguarda aprovação.

| Suíte | Base | Revisão |
|---|---:|---:|
| API e módulos anteriores | 91 | 91 |
| Interface anterior | 13 | 13 |
| Escalações históricas API | 0 | 3 |
| Escalações históricas interface | 0 | 1 |
| Total aprovado | 104 | 108 |
| Falhas | 0 | 0 |
| Ignorados | 0 | 0 |

Baseline 73,537 s; regressão 76,474 s. `node --check web/app.js` e `python -m compileall -q tiki tests` passaram. Logs `docs/test-logs/dev04_1/`. Chromium headless/Playwright com ponte para API real, sem playtest no computador do usuário. Motor, editor, report e competitions byte a byte inalterados (hashes em `unchanged.txt`).

## Aceitação

- `test_snapshot_transfer_delete_and_edit`: quatro listas independentes, atletas cadastrados e nomes livres, preservação após transferência/exclusão, correção e persistência, condições físicas e eventos preservados.
- `test_unknown_empty_partial_and_validation`: desconhecido, vazio, parcial; rejeição de ID repetido entre equipes ou funções, nomes livres repetidos na equipe, entrada vazia, ID novo inexistente, tipo e chave inválidos; homônimos com IDs distintos; eventos independentes da escalação; rollback.
- `test_backups_and_legacy_migration`: backup completo JSON e SQLite de dados com atleta excluído, preview sem escrita, merge idempotente, importação inválida atômica, leitura de JSON esquema 5 e SQLite sem campo, duas aberturas da base antiga.
- `test_lineups_create_view_edit`: formulário e consulta via navegador, quatro listas, seleção cadastrada e nome livre, edição de ID histórico excluído, lista desconhecida vs vazia, sem erro de JavaScript.
- Verificação adicional fora da contagem: banco e backups produzidos pelo código original dev.04, com edição, confronto, resultado com gol e partida ativa. Duas aberturas preservaram todos os dados anteriores e acrescentaram apenas as listas desconhecidas aos resultados. JSON/SQLite anteriores restauraram a mesma base; correção de escalação sem efeitos no restante da base; partida ativa retomada com comando real. Log `migration-real-dev04.txt`.

## Decisões e limites

Quatro listas opcionais, em ordem de inclusão, sem obrigatoriedade de 11 titulares ou 5 reservas; listas com nomes podem ser parciais. `null` indica desconhecido e `[]` indica lista explicitamente vazia. Não há marcador adicional de completude, posição tática, substituição ou minutos jogados. Nome livre e ID não são reconciliados por texto; IDs distintos permitem homônimos, nomes livres repetidos na mesma equipe são rejeitados. Não se exige que autor de gol ou cartão esteja listado, pois fontes históricas podem ser incompletas. Não altera condições físicas, escalações padrão, regras de jogo ou suspensões. PATCH com `lineups` substitui o objeto completo; omissão preserva. Nenhuma tabela nova, migração idempotente do JSON, exportação esquema 6 e leitura 1–5. Rollback mediante cópia pré-migração. Nenhuma regra esportiva consolidada substituída. Commit 05 permanece não iniciado.
