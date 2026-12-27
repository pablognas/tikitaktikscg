# Validação — v0.10.0-dev.05

**Commit 05 — feat/competition-match-integration** (etapa incremental, não hash Git). Base: ZIP exato da dev.04.1 aprovado. Escopo: ligação de confronto à partida, histórico comum, registro automático de gols/cartões/escalações, migração, backups e interface. Sem classificação automática, títulos ou páginas futuras. Nenhuma regra esportiva alterada.

## Testes executados

| Suíte | Base | Entrega |
|---|---:|---:|
| API original | 69 | 69 |
| Competições | 6 | 6 |
| Grupos | 5 | 5 |
| Confrontos | 5 | 5 |
| Histórico | 6 | 6 |
| Escalações históricas | 3 | 3 |
| Interface anterior | 14 | 14 |
| API integração | — | 5 |
| Interface integração | — | 1 |
| Total aprovado | 108 | 114 |
| Falhas finais / ignorados | 0 / 0 | 0 / 0 |

Execução de referência `TIKI_CHROMIUM=/usr/bin/chromium python -m unittest discover -s tests -v`: 108 em 81,980s, OK. Regressão completa após ajustes: 114 em 106,361s, OK. Testes de interface Chromium/Playwright com ponte HTTP para API real, em bancos temporários. `node --check web/app.js` e `python -m compileall -q tiki tests` aprovados. Os cinco testes de integração da API foram repetidos após fechar explicitamente uma conexão SQLite criada pelo teste de legado, 5/5 em 8,357s. Não houve mudança de código de produção após a regressão completa.

## Critérios verificados

- Criação manual de partida por confronto; mandos fixos, vínculo persistente, retorno à preparação, início/retomada; sem criação automática de jogos.
- Rejeição de mandos invertidos, segunda reserva de confronto, edição/exclusão enquanto reservado, resultado manual conflitante, novo vínculo de partida já vinculada e referência órfã na importação.
- Cancelamento libera reserva e não gera resultado. Partida normal concluída registra resultado único, gol, nomes, titulares/reservas, placar, cartões e metadados da edição. Comando desatualizado e vínculo repetido não duplicam.
- Injeção de falha na gravação do resultado durante o último comando: rollback do estado, versão e condições dos jogadores; repetição bem-sucedida após retirar a falha.
- Gols de pênalti em jogo e amarelos individuais; WO com placar em campo separado e vermelho; prorrogação seguida de disputa de pênaltis (placar de campo separado, nenhum gol de desempate registrado como gol). Preservação dos nomes após alteração/transferência/exclusão.
- Partidas avulsas entram no mesmo histórico; ligação explícita antiga mantém ID do resultado e condições físicas, requer confirmação para substituir manual. Exclusão do motor desvincula e preserva resultado; exclusão de resultado ainda associado é bloqueada.
- Importação/exportação JSON e SQLite com partida vinculada em andamento e encerrada, prévia sem alterações, merge idempotente, substituição integral, rollback de conflitos; legado real dev.04.1 aberto e restaurado nos dois formatos, sem perder estado ativo/manual e com exatamente um resultado avulso derivado. Reabertura idempotente.
- `match_engine.py`, `editor.py` e `report.py` idênticos ao ZIP-base, comparação byte a byte e SHA-256 em `test-logs/dev05/unchanged.txt`.

## Ocorrências durante os testes

Primeira regressão de API: 68/69, asserção antiga de exclusão esperava todos os registros não-motor iguais; atualizada apenas para refletir `match_id=null`, mantendo todas as demais comparações. A interface passou a chamar o painel de Resultados oficiais, e a asserção textual do teste correspondente foi atualizada. Nos novos testes houve falha por mock de falha ainda ativo no retry e código 404 de referência órfã (corrigido para rejeição 422 na validação cruzada); outra execução reutilizou o banco temporário da partida ativa para testar a restauração da partida encerrada, corretamente rejeitada por conflito de jogadores, e o teste passou ao utilizar destinos independentes. A regressão intermediária de 113 testes iniciou antes desse último ajuste de teste, apresentando a mesma falha; os logs foram mantidos. A regressão completa posterior passou 114/114, incluindo novo teste de amarelo e gol de pênalti. O aviso ResourceWarning de conexão não fechada no teste sintético foi corrigido e os 5 testes novos repetidos com sucesso. Nenhuma falha final.

## Decisões / limites para playtest

- Fonte única estatística: `results`; `matches` permanece para motor/súmula. IDs de resultados jogados são derivados deterministicamente de IDs de partidas, não de nomes/placares. Registros manuais antigos independentes não são conciliados automaticamente (podem representar a mesma partida, e o usuário deve reconciliar explicitamente se for o caso). Não há datas/temporadas inventadas para avulsas; não há classificação ainda.
- Associações protegidas por índices únicos parciais sobre os campos JSON e verificações cruzadas na API/restore. Cancelamento libera a reserva. Enquanto o confronto estiver associado ao motor, não se altera agenda diretamente. Correções confirmadas do resultado não reescrevem a súmula e não reaplicam condições. Exclusão do motor preserva resultado histórico; se quiser excluí-lo também, faça uma segunda ação explícita.
- Se houver registro manual no confronto, associação da partida jogada exige confirmação e substitui integralmente aquele registro. A política deve ser validada no playtest; não se altera resultado sem confirmação.
- Backup JSON esquema 7 (leitura 1–6); SQLite sem novas tabelas, dois índices e novos valores nos JSON existentes. Abertura de legado deriva resultado avulso por partida encerrada; rascunho/ativa/cancelada não cria resultado. Escalação ausente no legado permanece desconhecida. Backups parciais requerem dependências válidas. Para rollback usar backup pré-migração; não abrir banco atualizado em dev.04.1.
- Testes não foram realizados no PC do usuário; playtest da instalação e da política de exclusão/substituição permanece pendente. Sem suspensões automáticas, economia, classificação ou próximos commits.

## Checklist

Jogar confronto, conferir mandos; retornar à agenda e retomar; concluir e conferir gols, cartões, escalações, árbitro, placar e edição; cancelar outro confronto e reagendar; vincular partida avulsa anterior sem duplicar; conferir confirmação de substituição manual; testar backup/restauração; excluir motor preservando resultado; testar partida avulsa. Aguardar aprovação antes do Commit 06.
