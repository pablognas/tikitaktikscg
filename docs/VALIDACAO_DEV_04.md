# Validação — v0.10.0-dev.04

**Data:** 27/12/2026. **Escopo:** Commit 04 — Histórico esportivo e resultados manuais (`feat/historical-results`). Etapa incremental, não commit Git. Base exata `Tiki_Taktiks_Card_Game_v0_10_0_dev_03.zip`, aprovada pelo usuário ao solicitar o próximo commit; SHA-256 `aebccbedc85b88f50f2cb59a49ae09b643435c615126dbdcc7ca091ea20b7468`. Inclusão expressa de identificação dos autores de gols e sanções individuais. Base preservada. Aguardando aprovação.

| Suíte | Dev.03 | Dev.04 |
|---|---:|---:|
| API original | 69 | 69 |
| Competições | 6 | 6 |
| Grupos | 5 | 5 |
| Confrontos | 5 | 5 |
| Interface anterior | 12 | 12 |
| Resultados manuais API | — | 6 |
| Resultados manuais UI | — | 1 |
| Total aprovado | 97 | 104 |
| Falhas finais | 0 | 0 |
| Ignorados | 0 | 0 |

Baseline: 97 testes, 73,503 s. Regressão completa: 104 testes, 79,400 s. `node --check web/app.js` e `python -m compileall -q tiki tests` passaram. Comparação byte a byte: `match_engine.py`, `editor.py`, `report.py` inalterados. Logs em `docs/test-logs/dev04/`.

## Ocorrências de validação

- Na primeira execução de regressão da API houve falha intermitente em teste preexistente da disputa de pênaltis: a asserção de sigilo dependia da perspectiva retornada pelo último comando. O teste passou a consultar explicitamente a perspectiva adversária, sem relaxar a asserção nem modificar o motor. Regressão completa final passou.
- O teste de UI novo teve duas falhas iniciais de seletor/asserção (rótulo ambíguo e contagem de linhas da tabela aninhada); seletores corrigidos. Passou isoladamente e na suíte completa. Chromium headless/Playwright com ponte para FastAPI real; não foi realizado playtest no computador do usuário.
- Testes anteriores de backup foram adaptados à categoria `results` e à simulação do esquema legado. Preservadas as verificações de comportamento. Não foram inseridos dados sintéticos no banco de distribuição.

## Aceitação

| Critério | Evidência |
|---|---|
| Eventos, gols contra, cartões, nome histórico após transferência/exclusão, sem efeitos físicos | `test_historical_details_transfer_delete_and_no_physical_effect` |
| Resultados sem confronto/edição e dados parciais, desconhecido vs zero, cronologia | `test_partial_unknown_and_chronology` |
| Unicidade por confronto, correção/exclusão confirmadas, proteção de dependências e cancelamento | `test_fixture_unique_protection_and_correction` |
| Validação, WO e disputa separada | `test_validation_and_wo_shootout` |
| JSON/SQLite, preview, merge idempotente, conflito, parcial e rollback | `test_import_export_and_rollback` |
| JSON 4, SQLite legado, migração idempotente e restore confirmado | `test_legacy_schema4_restore_and_migration` |
| Registro individual pela interface, preenchimento de totais, edição, histórico e restauração da agenda | `test_fixture_result_individual_events_and_history` |

Verificação adicional fora dos 104: banco sintético criado pelo código dev.03 original, com edição, inscrições, confronto e partida ativa após escolha secreta do visitante. Dev.04 abriu duas vezes, preservou as categorias anteriores, importou JSON e SQLite originais, criou resultado manual com evento sem alterar jogadores/partida ativa e retomou a partida com sigilo preservado. Log `migration-real-dev03.txt`.

## Decisões e limites

- `results` é independente de `matches`; um resultado por confronto, `origin=manual`, `match_id=null`. Estado Concluído na interface é derivado da presença de resultado. Excluir resultado restaura a apresentação Agendado. Registro sem confronto pode repetir os mesmos clubes/placar, pois não se infere identidade histórica por texto. Não recadastrar partidas do motor antes da futura vinculação explícita.
- Eventos são snapshots embutidos no resultado: tipo, lado do atleta, ID opcional, nome histórico, minuto e notas. Não exigem que o atleta ainda pertença à equipe histórica. Gol contra beneficia o outro lado; não se deduz sanção por acúmulo. Registre amarelos e vermelho separadamente se for expulsão por segundo amarelo. Advertência verbal não é cartão. Totais podem ser desconhecidos mesmo havendo eventos parciais; só preencha pela contagem dos eventos se todos forem conhecidos. Sem dedução de desgaste ou suspensão.
- Ordem esportiva é preferível à data de inserção; referências explícitas, semana e data são priorizadas em categorias distintas. Para resultados com referências mistas, use uma ordem explícita uniforme. Empates de referência usam ID para ordenação determinística, não para inventar cronologia. Resultados históricos incompletos podem ser corrigidos posteriormente.
- Migração apenas aditiva, backup esquema 5 e leitura 1–4. Replace confirmado de legado pode esvaziar resultados, com backup automático; rollback requer cópia pré-migração. Nenhuma regra esportiva consolidada substituída; somente suporte administrativo.
- Não implementados: vincular partidas jogadas, geração automática de resultados a partir do motor, classificação, títulos, páginas dos clubes, retrospectos ou suspensões automáticas. Próximo Commit 05 somente após aprovação.
