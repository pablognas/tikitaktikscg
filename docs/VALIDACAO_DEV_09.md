# Validação — v0.10.0-dev.09

**Commit 09 — feat/head-to-head** (etapa incremental, sem repositório Git). Base: ZIP exato dev.08, aprovado pelo usuário ao solicitar o próximo commit. Somente retrospectos por par de clubes. Não há alteração esportiva, importação de fatos reais ou antecipação do Commit 10.

## Testes executados

| Suíte | Base | Entrega |
|---|---:|---:|
| API | 115 | 120 |
| Interface | 18 | 19 |
| Total | 133 | 139 |
| Falhas finais / ignorados | 0 / 0 | 0 / 0 |

`python -m unittest discover -s tests -v`: referência 133/133 (236,081 s), regressão final 139/139 (276,521 s), ambos com código extraído de ZIP em diretórios separados. Cinco novos testes API, um novo teste Chromium/Playwright com ponte para API real. Teste inicial de interface falhou por localização de seletor por rótulo acessível; foram acrescentados `aria-label` explícitos, repetição aprovada. Aproveitamento de referência acrescentado após teste isolado inicial e coberto pela regressão completa. `node --check web/app.js` e `python -m compileall -q tiki tests` passaram. Nenhum teste anterior alterado. Logs em `docs/test-logs/dev09/`.

## Cobertura

- URL e resposta canônicas por IDs de clubes; inversão mantém todos os dados e perspectivas, links nas duas homes, seleção de clube sem jogos, redirecionamento de URL invertida, detalhes históricos e navegação de retorno.
- Filtros simultâneos por competição cadastrada/nome histórico/sem identificação, temporada e mando; temporadas extraídas da data quando cabível. Opções do histórico integral do par, combinações vazias, rejeição de clube inexistente, par idêntico, filtro inválido ou mando de terceiro clube.
- Placar oficial inclusive WO, disputa separada, gols, V/E/D, aproveitamento e percentual de vitórias, maiores margens empatadas, últimos cinco por ordem esportiva, invencibilidade atual/máxima quando há cronologia confiável, cartões conhecidos/parciais. Exclusão e correção recalculam. Confronto agendado e partida ativa não contam; partida manual e motor encerrado contam uma vez cada. Vinculação repetida e exclusão do motor preservam o resultado existente.
- Consulta não altera exportação nem condições dos jogadores. Dados de JSON/SQLite restaurados reproduzem a consulta. Verificação de compatibilidade com banco sintético produzido pela dev.08 original: edição homologada, perfil institucional, resultado manual, partida encerrada e partida ativa; abertura direta, importação JSON e SQLite preservaram registros idênticos, edição protegida, prévia sem alteração, merge repetido sem duplicidade, reinício idempotente e retomada por comando real. Ver `migration-check.py` e `migration.txt`; executar build com PYTHONPATH da dev.08 (incluindo tests), check com dev.09 em pasta temporária. Não utiliza banco real do usuário.
- Comparação SHA-256: motor, editor, store, history, statistics, honours, profiles, competitions, report, data_import e todos os testes preexistentes iguais. API recebeu só rota e versão; data_export só versão; web recebeu navegação, comparação, estilos próprios e versão. Esquema 10 preservado, sem tabela nova.

## Decisões/limitações

A ordem canônica é por ID, não preferência do clube de origem. Filtros da home não são transferidos automaticamente; página do par tem filtros próprios mantidos na sessão. Mando é o clube cadastrado como mandante, não inferência de neutralidade. Aproveitamento usa referência fixa 3–1–0, não os pontos oficiais das edições. Invencibilidade somente no recorte selecionado, pelo placar oficial, com temporada identificável e cronologia confiável; sem jogos ou ordem insuficiente, retorna desconhecido. Últimos cinco seguem a ordenação convencional existente; registros com semana/ordem mas sem temporada podem ter posição apenas convencional, não cronologia comprovada. Cartões desconhecidos sinalizados com cobertura. Registros históricos por nome de competição não são ligados automaticamente a ID. Não houve teste no PC do usuário; playtest pendente. Não há nova migração de esquema; backup pré-atualização é recomendado para rollback.

## Entrega

ZIP completo `Tiki_Taktiks_Card_Game_v0_10_0_dev_09.zip`, raiz `tiki_taktiks_api/`, sem caches, bancos reais ou credenciais. Próximo: Commit 10, apenas após aprovação.
