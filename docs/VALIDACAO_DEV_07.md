# Validação — v0.10.0-dev.07

**Commit 07 — feat/club-honours** (etapa incremental sem repositório Git). Base: ZIP exato da dev.06 aprovada. Escopo: títulos históricos e encerramento/reabertura manual. Nenhuma regra esportiva substituída e nenhum Commit 08 antecipado.

## Testes executados

| Suíte | Base | Entrega |
|---|---:|---:|
| API | 104 | 109 |
| Interface | 16 | 17 |
| Total aprovado | 120 | 126 |
| Falhas finais / ignorados | 0 / 0 | 0 / 0 |

`python -m unittest discover -s tests -v`: referência 120/120, regressão final 126/126 (130,881 s). Logs completos em `docs/test-logs/dev07/`.

## Cobertura

- Nenhum título por liderança automática. Confirmação obrigatória e campeão inscrito. Sugestão de líder isolado com jogos; justificativa quando escolha diferente, empate ou falta de jogos. Confrontos agendados pendentes, inclusive com partida reservada, impedem fechamento.
- Título histórico com nome livre, competição ou edição; não cria confrontos, partidas nem resultados. Deduplicação por edição/competição e temporada, ou nome histórico normalizado e temporada se não há ID. Título manual coincidente reaproveitado no fechamento; divergência exige correção explícita.
- Encerramento bloqueia alterações de resultados, participantes, agenda, grupos e configuração. Reabertura explícita retira a homologação, não apaga resultados. Reconfirmação reutiliza o ID, mantendo a homologação mais recente; não há diário completo de revisões. Exclusão do motor mantém resultado como antes. Proteções no merge de backups. A correspondência entre nomes históricos diferentes não é inferida.
- Correção/exclusão de títulos manuais com confirmação. Vínculos de título protegem entidades relacionadas. Não há títulos compartilhados por edição; decisões especiais podem ser registradas com justificativa, mas o modelo possui um campeão por edição.
- Cinco novos testes de API cobrem confirmação, bloqueios, reabertura, reconfirmação, título histórico, duplicidade, correção, confrontos pendentes, justificativa, persistência, JSON e SQLite, prévia sem escrita, merge idempotente, replace e rejeição de referências inválidas/alterações em edição fechada.
- Teste de navegador com Chromium/Playwright e ponte para API real: registro e edição histórica, sugestão de campeão, encerramento, reabertura, controles de edição bloqueados e exportação de títulos. Não é execução no PC do usuário.
- Banco sintético gerado pela dev.06 original, com resultado oficial e partida vinculada ativa: abertura direta do SQLite, importação JSON e importação SQLite preservaram todos os registros, adicionaram categoria vazia, mantiveram reabertura idempotente, impediram encerramento prematuro e aceitaram comando real para retomar a partida. Ver `test-logs/dev07/migration.txt`.
- `node --check web/app.js` e `python -m compileall -q tiki tests` aprovados. `match_engine.py`, `editor.py`, `report.py`, `statistics.py` e `web/style.css` idênticos byte a byte à dev.06 (SHA-256 em `unchanged.txt`). A lógica de histórico recebeu apenas guardas para proteger edições encerradas; a fonte dos resultados não mudou.

## Ocorrências

Teste de interface inicialmente interrompido pelo limite de execução e depois revelou seletor de nome acessível exato ausente em Campeão. Rótulo explícito acrescentado; teste passou. Primeira regressão (126 testes) teve cinco falhas: asserção de categorias da exportação não contemplava `honours`, e quatro fixtures sintéticas legadas de testes ainda continham a nova tabela ou não incluíam a nova categoria vazia nas expectativas. Ajustados os testes para reproduzir esquemas históricos reais e verificar a categoria nova, sem remover asserções nem mudar a lógica do motor. Logs de ambas as rodadas preservados. As simulações de JSON antigo também excluem explicitamente a categoria criada nesta versão.

## Migração e rollback

Tabela nova `honours`, criada vazia e idempotente, sem dados inventados. Backups JSON esquema 9, leitura 1–8; SQLite anteriores aceitos. Faça cópia de `data/tiki.sqlite3` (ou caminho `TIKI_DB`) antes de iniciar a dev.07. Para rollback, restaure a cópia pré-migração em instalação dev.06. Merge não altera edição fechada; replace integral exige confirmação e guarda backup anterior. Nenhum banco real da campanha foi usado.

## Checklist de playtest

Registrar título antigo sem edição; tentar duplicar; corrigir; confirmar campeão de edição concluída; tentar encerrar com confronto pendente; verificar bloqueios; reabrir e corrigir placar; homologar novamente; exportar e restaurar; verificar mesa normal. Próximo Commit 08 — Home dos clubes somente após aprovação.
