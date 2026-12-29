# Validação — v0.10.0-dev.10

**Commit 10 — refactor/competition-release** (etapa incremental, não commit Git). Base: ZIP exato dev.09, aprovado pelo usuário ao pedir o próximo commit. Escopo: revisão integrada, migração histórica sintética, documentação e ajuste expresso de navegação por edição. Release estável depende de aprovação final.

## Execuções

| Suíte | Dev.09 original | Dev.10 |
|---|---:|---:|
| API | 120 | 120 |
| Interface | 19 | 20 |
| Total | 139 | 140 |
| Falhas | 0 | 0 |
| Ignorados | 0 | 0 |

As 28 suítes da referência e 29 da regressão foram executadas em diretórios independentes (ZIP original extraído e árvore de trabalho), com `python -m unittest discover -s tests -p '<arquivo>' -v`, em até cinco processos independentes; todas retornaram zero e OK. Logs individuais, status, script e hashes em `test-logs/dev10/`. `node --check web/app.js` e `python -m compileall -q tiki tests` aprovados. Chromium e Playwright foram usados com ponte para a API real. Não houve falha final nem teste ignorado. Testes de API preexistentes não alterados; sete arquivos de teste de interface foram adaptados apenas para abrir a rota da edição, preservando as verificações de funcionalidades. Um teste novo de navegador (1 teste) valida a lista e a página exclusiva, incluindo ordenação, situação, nenhuma consulta de classificação na lista, uma única consulta ao entrar, alteração, volta, exclusão de edição vazia, proteção de edição encerrada, rejeição de edição de outra competição e link direto da home de clube.

## Migrações verificadas

- Original v0.9.0-dev.12: script `migration-check.py` executado em dois ambientes (build09 com o ZIP original e seus helpers de teste, check com dev.10). Criou banco sintético real pelo API legado, com dois clubes, atletas, uma partida concluída e uma ativa. Abertura direta do SQLite, importação de JSON esquema 1 e SQLite legado preservaram todos os campos existentes e IDs; criaram um único resultado avulso sem inferência de competição. Categorias novas vazias. Reabertura idempotente, prévia sem alterações, merge repetido sem duplicação e retomada da partida ativa por comando real nos três modos.
- Cenário integrado sobre o banco legado migrado: duas edições, dois grupos, inscrição manual sem confrontos gerados, associação explícita de partida encerrada, resultados manuais, movimentação de grupo mantendo totais, classificação isolada por edição, campeão homologado, home do clube, carreira do jogador, retrospecto simétrico, round-trip JSON e SQLite esquema 10 com registros idênticos.
- Original dev.09: script `migration-dev09.py`, build com a dev.09 e check com dev.10. Banco sintético com edição encerrada, título, perfil institucional, resultado manual, partida encerrada e ativa. Abertura direta, JSON e SQLite preservaram todos os registros, edição protegida, prévia não alterou dados, merge idêntico não duplicou, reinício idempotente e retomada real da partida. Logs em `migration-v09.txt` e `migration-dev09.txt`.
- Execuções de migração adicionais são verificações por script, não incluídas na contagem de 140 testes.

## Integridade e decisões

A comparação SHA-256 confirma que os módulos Python permanecem iguais, exceto `api.py` e `data_export.py` (somente alteração de versão). CSS preservado; frontend altera rotas, listagem e links de retorno. Não há nova tabela, campo ou versão de schema. A listagem ordena pelo texto da temporada em ordem natural decrescente, não tenta inferir qual é a edição corrente. Criar edição permanece na lista, excluir edição vazia retorna à lista. A interface ainda carrega globalmente os dados administrativos; só a classificação e os painéis específicos passam a ser renderizados/consultados na edição escolhida. Não é paginação de banco. Nenhum dado real de Englaland inserido. Nenhum motor econômico, gerador de confrontos, regra esportiva ou disciplina automática introduzidos.

Limitações, procedimento de instalação e rollback: `MIGRACAO_E_RELEASE_V010.md`. Testes em bancos sintéticos e Chromium local; não houve playtest no computador do usuário ou com seu banco de campanha. Entrega dev.10, não versão estável. Próxima etapa somente após aprovação: publicar v0.10.0 ou corrigir achados de playtest.
