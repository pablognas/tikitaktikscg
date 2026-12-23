# Changelog — desenvolvimento v0.9

## v0.9.0-dev.02 — feat/history-delete-match

- Exclusão definitiva de partidas encerradas ou canceladas na tela de histórico e API, com confirmação na interface e controle de versão no servidor.
- Rascunhos e partidas em andamento devem ser cancelados primeiro.
- Preserva cadastros, condições físicas já gravadas e outras partidas. Exportações posteriores omitem o jogo excluído.
- Sem migração adicional ou alteração no motor de partidas.
- 44 testes aprovados (40 regressão + 4 novos); confirmação e atualização do histórico verificadas no Chromium.

## v0.9.0-dev.01 — feat/editor-delete-player

- Exclusão definitiva do cadastro pelo editor e API; não confundir com agente livre.
- Ajuste de escalações e rascunhos; bloqueio em partida ativa.
- Preservação dos snapshots de partidas e do histórico de transferências.
- Migração automática do SQLite e importação compatível com referências históricas.
- 40 testes aprovados (33 regressão + 7 novos).
- Sem mudanças no motor de partidas e sem antecipar os demais commits.

## Base

Interface / API v0.8.0 — 33 testes de referência.
