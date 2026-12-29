# Validação — v0.10.0-dev.01

**Entrega:** Commit 01 — Cadastro de competições (`feat/competition-editor`), etapa incremental sem repositório Git. Aguardando aprovação do playtest. Base original `0.9.0-dev.12`, SHA-256 verificado: `7ae143a7493cbc146aef99135c4a505e9923c5a104993e2366050fee7a1cafa6`.

## Resultados de execução

| Suíte | Base | Dev.01 | Falhas finais | Ignorados finais |
|---|---:|---:|---:|---:|
| API anterior (`test_api.py`) | 69 | 69 | 0 | 0 |
| Chromium anterior (7 arquivos) | 9 | 9 | 0 | 0 |
| API competições | — | 6 | 0 | 0 |
| Chromium competições | — | 1 | 0 | 0 |
| **Total** | **78** | **85** | **0** | **0** |

`node --check web/app.js` passou na base e na dev.01. Logs completos das suítes em `test-logs/`. A asserção antiga de conjunto exato de categorias de exportação foi ampliada para as oito categorias; nenhum outro teste anterior foi modificado. Uma primeira execução do novo teste de migração falhou por esperar a escolha privada do visitante na visão do mandante; a asserção foi corrigida para exigir privacidade e conferir a escolha no lado autorizado. Nova execução: seis aprovados. Nenhuma alteração do motor foi necessária.

Verificações adicionais executadas: criado banco sintético **com o código original dev.12**, contendo 2 equipes, jogadores, escalações, árbitro e partida ativa com escolha pendente; exportado JSON e SQLite antigos. Com a dev.01, aberto o SQLite duas vezes, comparadas todas as cinco categorias antigas e verificadas as três novas vazias; restaurados os dois formatos antigos e executado o comando seguinte da partida preservando a privacidade. Todos passaram. Os testes novos também cobrem duas edições independentes, participantes sem duplicação, IDs estáveis, alterações, referências inválidas, bloqueio de exclusão, rollback, preview, merge idempotente, replace confirmado com backup, escopos parciais, rejeição de esquema incompleto e round-trip novo.

A interface foi exercitada no Chromium com ponte para FastAPI TestClient real, incluindo criação, edição, participantes, recarga da lista, exportações e prévia/importação JSON. Não é teste de instalação no computador do usuário; a campanha real não foi usada. O navegador não testa o download binário em si nesta suíte; o round-trip SQLite foi verificado na API.

## Comparação de arquivos

Os arquivos `tiki/match_engine.py`, `tiki/editor.py` e `tiki/report.py` são byte a byte iguais à base, com SHA-256 respectivamente:

- `98a94c4d3687125506f36c2017f8693bdc6ae9330655fe5387833818dc62fd9d`
- `8e4302d9d283e25fe431adc99ff4be86d51b2dcf5760fcda94cb80e0e3dd9cf5`
- `5c491d2acc47d1058dbf778c08336861c24dd80620e000c8d62c1c10cbcd5ae3`

Também preservados `main.py`, scripts de inicialização, requirements, exemplos e sete arquivos de testes UI anteriores. Alterados apenas API global, store, exportação/importação, interface e a asserção de categorias acima; acrescentados módulo de cadastro, testes e documentação. Nenhuma regra de partida foi substituída.

## Decisões operacionais

- Temporada textual, não vazia; única por competição (comparação exata). Pontos inteiros não negativos, default 3–1–0 editável. Não há classificação nem desempates ainda.
- Participante removido é explicitamente desinscrito; se reinscrito, recebe novo ID. Seleção repetida ou edição de dados mantém IDs existentes. Bloqueio de exclusão de edição com inscritos e de competição com edições; sem cascata.
- Backups administrativos passam ao esquema JSON 2. Importação de esquema 1 ou SQLite anterior: merge preserva novos registros locais; replace integral confirmado substitui tudo e deixa categorias novas vazias, com backup prévio. Voltar à versão anterior requer a cópia pré-migração. Nenhum resultado associado por texto.
- Os documentos de `transition/` são o contexto original de entrada, exceto o roadmap atualizado para registrar a entrega. O ZIP original da dev.12 não está duplicado dentro do ZIP desta entrega; preserve-o separadamente para rollback.

## Checklist de playtest

1. Atualize usando cópia da campanha real e mantenha o backup pré-migração.
2. Abra Competições; crie uma competição e duas edições (ex.: 1871, 1872), com pontos 3–1–0 e 2–1–0.
3. Escolha participantes diferentes nas edições, edite nome, temporada e pontos; confira preservação das seleções. Reinicie o servidor e confira novamente.
4. Confira que não surgiu partida nova. Tente excluir edição com inscritos e competição com edições: deve bloquear.
5. Exporte JSON e SQLite e valide/restaure em um banco separado; confira os dados antigos e novos. Retome uma partida se houver.
6. Somente após aprovação: Commit 02 — Grupos e participantes. Não implementado nesta entrega.
