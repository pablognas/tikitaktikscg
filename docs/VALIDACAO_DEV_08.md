# Validação — v0.10.0-dev.08

**Commit 08 — feat/club-home** (etapa incremental, sem repositório Git). Base: ZIP exato da dev.07 aprovada. Escopo ampliado pelo usuário: home de clubes, cores, estádio, caixa, estatísticas gerais/coletivas/individuais com filtro por competição, home de jogadores com filtros simultâneos de clube e competição. Nenhum Commit 09 antecipado; nenhuma regra esportiva substituída.

## Testes executados

| Suíte | Base | Entrega |
|---|---:|---:|
| API | 109 | 115 |
| Interface | 17 | 18 |
| Total | 126 | 133 |
| Falhas finais / ignorados | 0 / 0 | 0 / 0 |

`python -m unittest discover -s tests -v`: baseline 126/126 (111,853 s); primeira regressão dos testes anteriores 126/126 (118,540 s); novos testes API 6/6 e UI 1/1; regressão completa 133/133 (125,364 s). Logs em `docs/test-logs/dev08/`. Após a regressão completa, acrescentada apenas coluna visual de advertências à tabela de rankings; a suíte de interface foi reexecutada (ver `regression-ui-final.txt`). `node --check web/app.js` e `python -m compileall -q tiki tests` aprovados.

## Cobertura

- Perfis vazios, ordenação de elenco, criação/edição/persistência de cores, estádio e caixa, validações de tipos e valores estritos, campos desconhecidos, filtros inválidos e IDs inexistentes.
- Coletivas: resultados manuais/vinculados/avulsos, filtro por ID/nome histórico/sem competição, títulos vigentes, inscrições e confrontos pendentes, maior margem, WO, pênaltis, últimos cinco e cobertura de cartões; correção e exclusão recalculam.
- Individuais: titular/entrada confirmada, reserva listado mas não utilizado ou não confirmado, sanção sem inferir atuação, gols contra, cartões, goleiros, nomes livres distintos de IDs, transferência e renomeação, exclusão do cadastro com carreira preservada, filtros simultâneos e combinação sem jogos. Resultado contraditório legado com um ID atribuído a ambos os lados é sinalizado e excluído da carreira até correção. Validações de gols sofridos superiores ao placar conhecido, duplicidade e ID em duas equipes.
- Partida real de teste: substituição de goleiro, finalização e encerramento pelo motor, gols sofridos atribuídos de acordo com eventos reais e placar de campo; exclusão da partida do motor não modifica o perfil esportivo. Proteção de edição encerrada preservada.
- JSON/SQLite esquema 10: preview sem alteração, merge idempotente, replace confirmado, restauração de perfis e participações, merge legado sem destruir campos adicionados, rejeição de dados inválidos. Sem nova tabela.
- Navegador Chromium/Playwright com ponte para a API real: navegação de ambas as homes, filtro de competição, edição de estádio/caixa/cores (incluindo seletor visual), resultado manual com goleiro e reserva utilizado, ranking de gols sofridos, navegação pelo resultado e carreira, filtro simultâneo de clube/competição e combinação vazia, menu recolhível. Não é instalação no computador do usuário.
- Banco sintético **gerado pela dev.07 original**, com resultado manual, partida encerrada com goleiro substituto, edição fechada, título manual e confronto ativo. Abertura direta do SQLite, importação JSON e importação SQLite preservaram todos os campos anteriores; novos campos desconhecidos e metadados do motor enriquecidos; reabertura idempotente, prévia sem escrita e merge repetido não duplicam; edição encerrada permanece protegida; comando real retoma partida ativa. Ver `migration.txt` e script `migration-check.py` (executar build no código dev.07 e check no dev.08, em pasta temporária).
- Motor `match_engine.py`, `report.py`, `statistics.py`, `competitions.py`, `honours.py`, scripts/requirements citados no log `unchanged.txt` idênticos à dev.07. Editor recebeu somente extensão de perfil e validação; histórico recebeu metadados opcionais e enriquecimento; API mantém coordenação de transações.

## Decisões/limitações

Caixa é saldo manual XL, em centésimos inteiros, inclusive saldo negativo conhecido, sem lançamentos automáticos. Nenhum valor ou dado real da campanha foi preenchido. Estatísticas calculadas de `results`, não de contadores independentes, não somam partidas sem resultado. Filtros por competição usam ID (todas edições) ou categoria textual histórica distinta; nome não identifica automaticamente um atleta ou competição cadastrada. Dados individuais históricos podem ser parciais: J conta participação confirmada, reserva relacionado não implica entrada, cartão isolado não comprova atuação, gols sofridos exigem atribuição. Em WO sem campo conhecido não presumir que titulares atuaram. WO e pênaltis de desempate não inventam gols sofridos; V/E/D coletivos e V/E/D das participações usam placar oficial. Correção de resultado exige compatibilidade dos dados de goleiro com placar de campo conhecido. Maior vitória/derrota usa margem e exibe todos empates. Não há minutos jogados, assistências, folhas salariais, premiações, nem retrospecto de um par de clubes neste commit. Em jogos antigos cujo log do motor já foi excluído ou esteja incompatível com correção histórica, metadados faltantes permanecem desconhecidos, devendo ser preenchidos manualmente. Não há cadastro separado de estádios ou escudos fictícios.

## Migração e rollback

Campos `colors`, `stadium`, `cash_cents` no JSON existente de `teams`; `performance` no de `results` (sem tabelas adicionais). Migração idempotente; backups JSON passam ao esquema 10, leitura dos esquemas 1–9 e SQLite anteriores. A edição fechada não tem seu resultado oficial reescrito; metadados históricos ausentes podem ser recuperados de súmula retida. Merge antigo omisso preserva campos novos, enquanto divergência explícita ainda aborta. Faça cópia do banco antes de usar dev.08; para voltar à dev.07, restaure a cópia anterior. Não utilize o banco atualizado na versão anterior.

## Checklist de playtest

Abrir clube com e sem histórico/elenco; editar cores, estádio e caixa; filtrar por competição e verificar títulos/agenda/resultados; conferir maiores vitórias/derrotas e rankings; corrigir resultado manual com entrada e goleiro; abrir jogador transferido; combinar clube e competição, inclusive combinação vazia; encerrar jogo com substituição, verificar estatísticas; conferir persistência/backup; usar a mesa normalmente. Próximo Commit 09 — Retrospectos entre clubes somente após aprovação da dev.08.
