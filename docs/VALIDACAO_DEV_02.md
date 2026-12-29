# Validação — v0.10.0-dev.02

**Data:** 27/12/2026. **Escopo:** Commit 02 — Grupos e participantes (`feat/competition-groups`). Etapa incremental, sem criação de commit Git. Base exata: `Tiki_Taktiks_Card_Game_v0_10_0_dev_01.zip`, aprovada pelo usuário ao pedir o próximo commit; SHA-256 calculado: `34efc9edf628302e101f2d5b14eaeee1f7569eee8cf0faa1d6d8bc89bab54491`. ZIP base não foi alterado. A entrega atual aguarda aprovação.

## Referência e regressão efetivamente executadas

| Suíte | Dev.01 base | Dev.02 |
|---|---:|---:|
| API anterior (test_api.py) | 69 | 69 |
| Competições (test_competitions.py) | 6 | 6 |
| Interface anterior (8 arquivos) | 10 | 10 |
| Grupos (test_groups.py) | — | 5 |
| Grupos UI (test_groups_ui.py) | — | 1 |
| Total aprovado | 85 | 91 |
| Falhas finais | 0 | 0 |
| Ignorados | 0 | 0 |

A execução inicial conjunta da referência excedeu o limite do ambiente, sem conclusão; os logs parciais foram preservados como `baseline-interrompida-*`. A referência foi repetida a partir de cópia isolada da dev.01 original: 69 API, 6 competições e 10 UI, todos passaram. Na regressão, os 69 métodos de `test_api.ApiTests` foram distribuídos em quatro processos independentes (18, 17, 17, 17), sem sobreposição; as suítes de competições/grupos e os arquivos UI foram executados separadamente. Logs brutos em `docs/test-logs/dev02/`. `node --check web/app.js` e compilação Python passaram. Chromium headless com Playwright e ponte para a API real FastAPI/TestClient, não instalação no computador do usuário.

Os únicos ajustes em testes anteriores foram incluir as duas novas categorias na asserção do backup completo e remover as duas tabelas novas na fixture que reproduz um banco legado v0.9. Nenhuma asserção de comportamento anterior foi eliminada. Os arquivos `match_engine.py`, `editor.py` e `report.py` permanecem idênticos aos da base:

- `match_engine.py`: SHA-256 `98a94c4d3687125506f36c2017f8693bdc6ae9330655fe5387833818dc62fd9d`
- `editor.py`: SHA-256 `8e4302d9d283e25fe431adc99ff4be86d51b2dcf5760fcda94cb80e0e3dd9cf5`
- `report.py`: SHA-256 `5c491d2acc47d1058dbf778c08336861c24dd80620e000c8d62c1c10cbcd5ae3`

## Critérios de aceitação

| Critério | Evidência |
|---|---|
| Criar, renomear, ordenar vários grupos | API `test_manual_distribution_identity_and_order`, UI `test_groups_move_rename_order_and_history` |
| Edições independentes e grupo opcional | Criação de duas edições, grupo homônimo em edições distintas, início e retorno sem grupo |
| A muda do grupo 1 para o 2, preserva participação | Fixture A/B/C/D; ID e registros base de participações idênticos; uma única lista por equipe |
| Movimentação não produz confrontos | `GET /matches` vazio durante cenário sintético; nenhuma tabela de confrontos ou classificação criada |
| Histórico persistente e idempotência | Origem/destino, sequência por participação, momento com fuso; reabrir banco; repetir grupo atual não gera evento |
| Grupo de outra edição, duplicidade, erros | 422/404/409, rollback da seleção de participantes e rejeição de histórico inválido em importação |
| Backups e migração | JSON 3/SQLite, parcial por dependências, preview sem escrita, merge idempotente, replace com confirmação, JSON 1/2 e SQLite antigos |

Verificação adicional (fora da contagem de 91): a dev.01 original gerou um banco temporário sintético com duas equipes, participantes e uma partida ativa após escolha secreta do visitante. A dev.02 abriu o banco duas vezes, preservou todas as oito categorias antigas e inicializou as novas vazias. Importou os backups JSON 2 e SQLite da dev.01 real em bancos separados; criou grupo, moveu participante, conferiu versão da partida e privacidade e executou comando do mandante para retomá-la. Todos os asserts passaram. Nenhum dado de campanha foi incluído.

## Decisões técnicas e limites

- Grupo atual é derivado do último evento do histórico (`group_moves`), não duplicado no registro `participations`. API consulta `group_id`; backup completo preserva a fonte de verdade. Exportação parcial de participações traz somente a identidade base; importar também grupos e movimentos para reconstruir pertencimento. `null` significa sem grupo.
- Ordem visual inteira não negativa; nomes de grupo únicos por edição sem distinção de caixa; nomes atuais são exibidos no histórico, sem snapshot do nome antigo. O momento é administrativo, não cronologia esportiva. A primeira alocação é uma movimentação a partir de `null`.
- Exclusão somente de grupo sem histórico, e participante sem histórico. Mesmo depois de retornar a sem grupo, o vínculo histórico permanece protegido. Sem mecanismo de apagar/corrigir histórico neste commit; restauração integral continua uma operação explícita com backup.
- Grupos não guardam pontos. Preservação futura dos totais decorre do ID estável e da futura fonte única de resultados, não de estatísticas já implementadas. Não há confronto, resultados vinculados, classificação, títulos ou automação de regras neste commit.
- Migração aditiva; restaurar backup anterior à migração para retornar à dev.01. Consulte README para uso, endpoints e portabilidade. Nenhuma regra consolidada foi substituída.

## Playtest manual

1. Cadastre grupos A e B em uma edição com quatro clubes; distribua manualmente.
2. Mova um clube de A para B, depois para Sem grupo. Confirme uma única ocorrência, histórico das três alocações e ID original.
3. Renomeie/reordene um grupo, atualize a página e reinicie o servidor. Confira persistência.
4. Tente excluir grupo e participação com histórico: a operação deve ser bloqueada; teste excluir um grupo nunca utilizado.
5. Exporte JSON/SQLite e restaure em pasta separada; confira grupos, histórico, participantes e partidas já existentes. Não houve criação de partida automática.

Próximo: **Commit 03 — Cadastro manual de confrontos**, apenas após aprovação desta entrega.
