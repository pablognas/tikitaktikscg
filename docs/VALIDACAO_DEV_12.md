# Validação — v0.10.0-dev.12

Etapa incremental `feat/player-origin-filters` sobre o ZIP original dev.11, não commit Git. Escopo: filtros de origem do jogador e do clube da carta com E/OU; sem alterar regras esportivas, mercado ou dados persistidos.

| Suíte | Referência dev.11 | Dev.12 final |
|---|---:|---:|
| API | 124 | 128 |
| Interface | 21 | 22 |
| Total | 145 | 150 |
| Falhas finais | 0 | 0 |
| Ignorados | 0 | 0 |

Cada arquivo test_*.py foi executado isoladamente via unittest discover, com até cinco processos paralelos e bancos temporários, sobre árvores distintas. Logs `test-logs/dev12/baseline/` e `regression/`. Quatro novos testes de API: interseção/união inclusiva e desconhecidos; critério isolado e normalização; combinação com clube atual, agentes livres, ordenação e transferência; consultas sem escrita e restauração JSON/SQLite. Um teste de navegador com filtros combinados, busca, ordenação, clube e agentes livres. Chromium/Playwright com ponte TestClient para API real; não testado no computador do usuário. Na primeira execução do teste novo de interface, o seletor acessível não foi localizado; inclusão de aria-label explícito corrigiu o teste. Logs inicial e final preservados. Nenhum teste anterior alterado. `node --check web/app.js` e `python -m compileall -q tiki tests` aprovados.

## Compatibilidade

`test-logs/dev12/compatibility-dev11.py`: base sintética criada pelo código exato dev.11 contendo origens, edição homologada, resultado manual, partida encerrada, perfil e partida ativa. Abertura direta, importação JSON e SQLite, prévia sem escrita, merge idempotente, reabertura e retomada por comando real; todos os registros idênticos antes do comando e filtros funcionais. Log `compatibility-dev11.txt`. Verificações adicionais não contadas nos 150. Esquema 11 preservado; nenhum dado novo ou migração estrutural. Hashes em `hashes.txt`: módulos do motor, histórico, exportador de súmulas, classificação, perfis, títulos, competição, retrospecto e persistência inalterados. Editor apenas acrescenta predicado de filtro; API estende consulta e versão; data_export somente versão. Não foi incluído banco da campanha.

## Decisões e limites

Origem usa `nationality`, país da carta usa `printed_country`. Cada seletor tem países extraídos do campo correspondente, não há catálogo ou correspondência automática entre países. Igualdade NFC, sem distinção de caixa e espaços externos; não equipara nomes em outros idiomas ou grafias diferentes. OU inclusivo, E padrão; com apenas um filtro ativo o operador fica desabilitado. Sem critério ativo não filtra por origem; dados nulos não satisfazem critérios ativos, mas podem aparecer se o outro corresponder em OU. Filtros geográficos combinam por E com busca/clube atual/agente livre; ordenação preservada. Preferência geográfica em memória da sessão, sem persistência. Colunas exibem origens; novo jogador usa clube selecionado na listagem como preenchimento inicial, sem presumir origem da carta. Não impõe restrições de contratação: é ferramenta de consulta. Atualizar/rollback com cópia prévia do banco conforme README. Aguardar aprovação da dev.12.
