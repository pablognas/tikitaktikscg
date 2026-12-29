# Validação — v0.10.0-dev.03

**Data:** 27/12/2026. **Escopo:** Commit 03 — Cadastro manual de confrontos (`feat/manual-fixtures`). Etapa incremental, sem criação de commit Git. Base exata `Tiki_Taktiks_Card_Game_v0_10_0_dev_02.zip`, aprovada pelo usuário ao pedir o próximo commit; SHA-256 `92ad2aa717b8c49148684d156fbdac1bac3d6f660b9d8d8f8be6d713d2d2ee3d`. Base preservada. A entrega aguarda aprovação.

## Testes executados

| Suíte | Dev.02 | Dev.03 |
|---|---:|---:|
| API anterior (`test_api.py`) | 69 | 69 |
| Competições | 6 | 6 |
| Grupos | 5 | 5 |
| Interface anterior | 11 | 11 |
| Confrontos API | — | 5 |
| Confrontos UI | — | 1 |
| Total aprovado | 91 | 97 |
| Falhas finais | 0 | 0 |
| Ignorados | 0 | 0 |

A referência foi executada sobre uma cópia isolada do ZIP original e a regressão em suítes independentes. Logs em `docs/test-logs/dev03/`. O novo teste UI foi executado isoladamente e também na suíte UI completa; conta uma vez. Houve uma execução de regressão interrompida por timeout do ambiente, repetida integralmente com êxito. O teste novo de navegador inicialmente falhou por localização de rótulo de select; foram acrescentados nomes acessíveis explícitos aos controles novos. A execução seguinte falhou por ambiguidade entre opção e célula Cancelado; o seletor do teste foi restringido à célula. Logs das duas falhas de UI preservados. A execução final isolada e a regressão UI completa passaram. Chromium headless com Playwright, ponte real para FastAPI/TestClient; não houve teste no computador do usuário.

`node --check web/app.js` e compilação Python passaram. Os únicos ajustes em testes anteriores foram acrescentar a categoria de backup `fixtures` e removê-la nas fixtures que reproduzem bancos legados, incluindo o esperado vazio no teste legado de grupos. As asserções anteriores de comportamento foram mantidas. Comparação byte a byte com base confirmou `match_engine.py`, `editor.py`, `report.py` inalterados.

## Critérios de aceitação

| Critério | Evidência |
|---|---|
| A×B no mesmo grupo; A×C intergrupos; par repetido | `test_same_intergroup_repeated_pair_and_move` |
| Agenda inicialmente vazia, mudança de grupo preserva agenda | Mesmo teste, comparação de todos os registros e reabertura |
| Edição, consulta, filtros combinados, cancelamento e exclusão | `test_edit_filter_cancel_delete`, `test_manual_fixtures_form_filters_and_delete` |
| Participante inexistente/de outra edição, mesmo clube, campos inválidos, proteção de dependências | `test_invalid_and_dependency_rollback` |
| Backup integral/parcial, preview, merge sem duplicação, conflitos e rollback | `test_backup_roundtrip_partial_conflict` |
| Compatibilidade com JSON 3, SQLite dev.02, migração idempotente e restore confirmado | `test_dev02_backup_and_migration` |

Verificação adicional fora dos 97: a dev.02 original gerou banco sintético com edição, grupos, movimentação e partida ativa após escolha secreta do visitante. A dev.03 reabriu o banco duas vezes, preservou todas as categorias anteriores, importou JSON e SQLite originais, criou confronto independente e retomou a partida após confirmar privacidade e versão. Log `migration-real-dev02.txt`. Dados de teste não incluídos na campanha distribuída.

## Decisões técnicas e limites

- `fixtures` referencia edição e participantes por chave composta `(edition_id, team_id)`. Não referencia grupos. ID e edição imutáveis. Nenhuma unicidade por par, rodada ou data: repetição deliberada permitida, mesmo com campos idênticos. Idempotência da importação é por ID, não por par.
- Rodada é rótulo textual, semana opcional inteira positiva, data opcional ISO civil; não há teto de semanas esportivas específico. Não inferir datas para calendário fictício. Ordem de listagem apenas administrativa; não é ordem oficial dos resultados futuros.
- Situações `scheduled`/`cancelled` (default `scheduled`). Cancelamento conserva registro, edição e reagendamento permitidos, não cria resultado; exclusão explícita da UI com confirmação. Participação com confronto, inclusive cancelado, fica protegida; deve-se excluir o confronto antes de remover participante. Sem proteção de resultados ainda porque não há resultados neste commit.
- API e UI não criam partidas, resultados ou classificação. Nenhuma regra esportiva consolidada substituída. Histórico oficial, vínculo ao motor e tabelas ficam para commits posteriores.
- Migração aditiva cria somente tabela e índice novos. JSON 4 lê 1–3; SQLite de esquemas anteriores aceito. Merge legado preserva agenda; replace legado confirmado pode esvaziá-la e guarda backup. Rollback requer cópia pré-migração da dev.02. Consulte README.

## Playtest manual

1. Abra edição com clubes em dois grupos, verifique agenda vazia.
2. Cadastre A×B no mesmo grupo, A×C entre grupos e segundo A×B em outra rodada.
3. Filtre por rodada, clube e situação; edite mando e semana/data, cancele e reagende um confronto.
4. Mova um clube de grupo, confirme que os confrontos não mudaram. Tente remover inscrição com confronto; deve ser bloqueado.
5. Exclua um confronto sem resultado, reinicie servidor, confira agenda e partidas antigas. Exporte e restaure JSON/SQLite em instalação separada.

Próximo: **Commit 04 — Histórico esportivo e resultados manuais**, apenas após aprovação desta entrega.
