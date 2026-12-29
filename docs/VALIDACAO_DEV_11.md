# Validação — v0.10.0-dev.11

Commit incremental adicional `feat/management-metadata-and-player-sort` sobre o ZIP original dev.10. Não é um commit Git; sem alteração de regras esportivas. Escopo expresso: nacionalidade de árbitros, contrato restante de jogadores, treinadores, ordem visual da mesa e ordenação dos jogadores.

## Testes efetivamente executados

| Suíte | Referência dev.10 | Dev.11 final |
|---|---:|---:|
| API | 120 | 124 |
| Interface | 20 | 21 |
| Total | 140 | 145 |
| Falhas finais | 0 | 0 |
| Ignorados | 0 | 0 |

Cada arquivo `test_*.py` da referência e da regressão executado isoladamente com unittest, até cinco processos paralelos, em árvores de código separadas e bancos temporários. Quatro novos testes de API: nacionalidade/contrato e transferências, CRUD/validação de treinador, três modos de ordenação com atributos desconhecidos, backups atuais e merge legado. Um novo teste de navegador: formulários, filtros de ordenação, home do jogador, clube e treinadores, conservação da escalação salva, mandante primeiro apesar de posse inicial visitante. Chromium/Playwright com TestClient e ponte para API real; não testado no computador do usuário. Logs em `test-logs/dev11/`.

Na primeira regressão, `test_initial_lineups_in_match_timeline` falhou porque a asserção anterior exigia goleiro mandante no último painel. A asserção foi atualizada para verificar a ordem home/away e ambos os goleiros; os três testes da suíte de escalação passaram na repetição. Log inicial e log da repetição preservados. Os testes antigos de persistência foram ajustados somente quanto à nova categoria `coaches`, aos esquemas legados simulados e à versão 11 esperada. Nenhuma asserção de regra de partida removida. `node --check web/app.js` e `python -m compileall -q tiki tests` aprovados.

## Migração real sintética

`test-logs/dev11/migration-dev10.py`: build pelo código exato dev.10, com edição homologada, resultado manual, partida encerrada, perfil institucional e partida ativa. Verificação pelo código dev.11: SQLite direto, importação JSON esquema 10 e importação SQLite antigo, prévia sem alteração, merge idempotente, todos os registros preservados (somente campos desconhecidos e categoria vazia novos), retrospecto simétrico, edição encerrada ainda protegida e partida ativa retomada por comando real. Logs em `migration-dev10.txt`. Testes adicionais de script, não contados nos 145.

## Decisões e limites

Contrato em semanas restantes (inteiro >= 0 ou null), manual, sem vencimento/renovação automáticos, novo contrato informado na transferência ou desconhecido se omitido, agente livre na transferência limpa contrato. Moral é inteiro, inclusive negativo, sem efeitos no jogo; formação favorita texto livre; clube opcional e possibilidade de vários treinadores por clube. Nacionalidade antiga desconhecida. Não reescrever snapshots históricos. Ordenação de atributos impressos decrescente; OVR desconhecido depois dos valores conhecidos em cada conjunto; preferências em memória durante a sessão. Seleções e condições de escalação preservadas. Mesa apenas visual, sem alteração da ordem de jogadas. Não foram adicionados dados reais da campanha.

Comparação de hashes em `hashes.txt`: motor, report, histórico, competição, títulos, classificação, perfis e retrospectos preservados. O esquema novo 11 acrescenta a tabela coaches e dois campos JSON opcionais. Importação 1–11. Para rollback, use backup pré-atualização da dev.10. Aguardar aprovação da dev.11 antes da versão estável.
