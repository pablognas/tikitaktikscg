# Roadmap incremental — v0.10.0

**Base:** `0.9.0-dev.12` (ZIP original). **Estado atual:** 6/10 implementados; Commits 01 a 05 (incluindo revisão dev.04.1) aprovados; Commit 06 implementado na dev.06, aguardando playtest/aprovação. O usuário aceitou a ordem em 27/12/2026. Não executar vários commits na mesma entrega. Cada pacote é cumulativo e completo, e o próximo só começa depois da aprovação do anterior.

## Ordem e limites de escopo

### [x] 01 — Cadastro de competições (`feat/competition-editor`)

Entrega `v0.10.0-dev.01`. Criar módulo independente `competitions.py` (nome sugerido), esquema/migração, endpoints e tela de cadastro e consulta de competições e suas edições (nome, temporada, configuração básica de pontos), seleção manual dos participantes vinculados aos IDs de equipes. Sem grupos ainda, sem confrontos, sem estatísticas. O Commit 02 expande a gestão de participantes com grupos e mudanças. Não é necessário implementar o motor de tabela agora.

Aceitação: criar/editar/listar duas edições da mesma competição, selecionar participantes sem duplicação, validar IDs, manter participantes após edição, recarregar servidor, abrir banco v0.9 sem perder dados, exportar/importar JSON e SQLite com as novas entidades, importar backup antigo sem dados novos, preservar todos os testes anteriores. Política de exclusão deve proteger dependências; não gerar partidas em nenhuma operação.

### [x] 02 — Grupos e participantes (`feat/competition-groups`)

Entrega `dev.02`. Criar, renomear e organizar grupos dentro de uma edição; distribuir e mover participantes manualmente; permitir competição sem grupos; histórico de alterações de grupo. Participação permanece a mesma. Não criar classificação nem confrontos ainda.

Aceitação: criar múltiplos grupos, mudar A do grupo 1 para o grupo 2 e preservar ID de participação; validar grupo de outra edição; não duplicar clube em duas listas; manter histórico e backups. Testar movimentação com dados simulados de referência sem depender de estatísticas ainda não implementadas.

### [x] 03 — Cadastro manual de confrontos (`feat/manual-fixtures`)

Entrega `dev.03`. Criar, editar, consultar, filtrar, agendar e excluir confrontos sem resultado. Mandante/visitante distintos e participantes da mesma edição. Permitir intergrupos e repetição deliberada do par em datas distintas. Não gerar calendário, confronto, chave ou turno automaticamente; não executar partida a partir do confronto ainda.

Aceitação: confronto A×B no mesmo grupo, A×C entre grupos, dois A×B distintos, rejeição de clube não participante e de autocontenção, edição de rodada/mando quando permitido, mudança de grupo sem modificar agenda, importação/exportação e persistência. Lista de confrontos fica vazia após cadastrar participantes/grupos.

### [x] 04 — Histórico esportivo e resultados manuais (`feat/historical-results`)

Entrega `dev.04`. Criar fonte de resultados históricos independente do motor (`history.py`, sugestão); registrar resultado em confronto existente ou diretamente no histórico, inclusive amistosos sem competição; campos disciplinares opcionais, data/ordem esportiva. Inclusão expressa: eventos de gol e sanção individual com identificação de atleta, nome histórico e minuto opcional. Permitir correção/exclusão com confirmação, proteger resultado único por confronto. Integrar a listagem com histórico existente sem duplicar nem simular partidas. Não alterar condições físicas, não gerar escalação fictícia.

Aceitação: registro de placar histórico sem atletas/árbitro, placar e cartões válidos, cartões desconhecidos distintos de zero, histórico em ordem esportiva, correção/exclusão, um resultado ativo por confronto, manutenção das condições físicas, exportação/importação. Preparar dados para o Commit 06, sem construir tabela antecipadamente.

**Complemento expresso do usuário (dev.04.1):** registrar escalações históricas opcionais de mandante e visitante, separando titulares e reservas. Preservar nomes históricos e IDs opcionais; permitir listas parciais ou desconhecidas, sem impor regras do motor. Consultar e corrigir; manter backups e testes. Commit 05 somente após aprovação da revisão.

### [x] 05 — Integração com o motor de partidas (`feat/competition-match-integration`)

Entrega `dev.05`. Botão Jogar em confronto; preparar com mandos e identidade do confronto; persistir vínculo e registrar resultado/cartões após conclusão em transação única; vincular partidas encerradas antigas por ação explícita; tratar cancelamento, exclusão e conflitos. Registrar também partidas avulsas no histórico comum sem duplicidade (inclusive legado conforme migração ou leitura explicitamente definida). Não inferir edição por texto.

Aceitação: finalizar partida normal, prorrogação, disputa e WO conforme regras existentes; obter resultado único com gols oficiais/cartões, não contabilizar rascunho/cancelada; persistir vínculo ao retomar; repetir comando/vinculação sem duplicar; validar mandos; não substituir resultado manual sem confirmação; verificar política de exclusão/desvinculação. Não recalcular desgaste na vinculação. Testar restauração no meio do jogo e após encerramento.

**Entrega dev.05:** política de exclusão preserva resultado oficial desvinculado; jogos encerrados legados viram resultados avulsos por ID sem inferir edição. Cancelamento libera a agenda. Relatório em `../VALIDACAO_DEV_05.md`.

### [x] 06 — Classificação automática (`feat/competition-standings`)

Entrega `dev.06`. Implementar `statistics.py` ou equivalente, tabelas geral e por grupo, pontos configuráveis, critérios de desempate, PTS/J/V/E/D/GP/GC/SG/CA/CV/Últ.5. Usar resultados oficiais como fonte única. Incluir clubes sem jogos; sinalizar dados incompletos. Definir política do confronto direto multilateral e cartões ausentes, conforme especificação.

Aceitação: exemplo A/B/C/D da especificação; mudança de grupo sem perder pontos/gols/cartões; jogo entre grupos computa para ambos; correção e exclusão recalculam; pontos 2–1–0 e 3–1–0; empates com pênaltis e WO; últimos 5 em ordem esportiva; empate de critérios, confrontos ausentes e mais de dois clubes; mesmo agregado na classificação geral e por grupo. Nenhum confronto gerado.

**Entrega dev.06:** classificação derivada em consulta, critérios configuráveis, minitabela balanceada sem reaplicação, cartões parciais sinalizados e cronologia incompleta marcada. Relatório `../VALIDACAO_DEV_06.md`.

### [x] 07 — Títulos e encerramento (`feat/club-honours`)

Entrega `dev.07`. Encerrar edição por decisão do usuário e confirmar campeão (sugestão pela tabela); cadastrar/editar títulos históricos com competição e temporada, inclusive sem edição correspondente. Evitar duplicidade, não atribuir título a líder de edição em andamento. Definir política explícita para edição encerrada e correções.

Aceitação: campeão confirmado uma vez, registro de título histórico sem reencenar copa, não duplicar registros, correções explícitas, persistência e backups.

### [x] 08 — Home dos clubes e jogadores (`feat/club-home`)

Entrega `dev.08`. Página acessível pela listagem de equipes com nome, dados disponíveis, elenco ordenado e atributos, títulos, competições, estatísticas e últimos jogos, atalhos reais para edição/escalação/agenda/histórico. Preparar área de retrospectos; links para páginas de confronto só quando funcionais no Commit 09.

Aceitação: abrir clubes com e sem histórico/títulos/elenco; mudanças do cadastro refletem elenco atual; resultados históricos preservados; estatísticas batem com a fonte; navegação funciona, menu recolhível e mesa preservados.

**Ampliação expressa em 28/12/2026:** cores, estádio, caixa manual, estatísticas gerais/individuais/coletivas filtráveis por competição; home de jogadores com estatísticas da carreira filtráveis por clube e competição simultaneamente. Registrar entradas e gols sofridos atribuídos quando disponíveis. Entrega dev.08, relatório `../VALIDACAO_DEV_08.md`. Não antecipar retrospectos entre dois clubes.

### [x] 09 — Retrospectos entre clubes (`feat/head-to-head`)

Entrega `dev.09`. Página compartilhada por par de clubes, links nas homes, totais de jogos/vitórias/empates/gols, histórico cronológico e últimos cinco; filtros por competição, temporada e mando; maiores vitórias/aproveitamento/invencibilidade se implementáveis sem ampliar risco. Usar única fonte de resultados. Separar pênaltis de desempate.

Aceitação: página A×B e B×A mostram mesmos jogos com perspectiva coerente; filtros recalculam; resultados manuais e jogados aparecem uma só vez; correção/exclusão atualiza retrospecto; clube sem confronto não tem estatística inventada.

**Entrega dev.09:** par canônico, filtros por competição/temporada/mando, histórico oficial, maiores vitórias por margem, aproveitamento de referência 3–1–0, invencibilidade quando cronologia confiável. Sem persistência nova; esquema 10. Relatório `../VALIDACAO_DEV_09.md`.

### [x] 10 — Consolidação e migração histórica (`refactor/competition-release`)

Entrega `dev.10`, posteriormente `v0.10.0` após aprovação. Revisar integrações, dados de várias temporadas, migrações/backups, testes e documentação. Não inventar resultados para preencher a história real da campanha. Se houver migração de registros de Englaland, usar somente fontes verificadas e autorização específica; testes de migração podem usar fixture sintética claramente identificada.

Aceitação: atualizar banco v0.9 realista de teste, importar JSON/SQLite legado e novo, várias edições e grupos, misturar resultados manuais e jogados, movimentar grupos, fechar competição e atribuir títulos, verificar home e confrontos, retomar partida em andamento, conferir round-trip de backup e regressão da mesa. Entregar documentação de migração e rollback, lista de limitações e versão final somente após aprovação.

## Controle de entrega

| Commit | Estado |
|---|---|
| 01 | Implementado em dev.01; aprovado ao solicitar o próximo commit |
| 02 | Implementado em dev.02; aprovado ao solicitar o próximo commit |
| 03 | Implementado em dev.03; aprovado ao solicitar o próximo commit |
| 04 | Implementado em dev.04 e dev.04.1; aprovado |
| 05 | Implementado em dev.05; aprovado |
| 06 | Implementado em dev.06; aprovado |
| 07 | Implementado em dev.07; aprovado ao solicitar o próximo commit |
| 08 | Implementado em dev.08 (escopo ampliado); aprovado ao solicitar o próximo commit |
| 09 | Implementado em dev.09; aprovado ao solicitar o próximo commit |
| 10 | Implementado em dev.10; base da etapa adicional solicitada |
| 11 (adicional) | Implementado em dev.11; base da etapa adicional solicitada |
| 12 (adicional) | Implementado em dev.12; aprovado ao solicitar o próximo commit |
| 13 (adicional) | Implementado em dev.13; base da etapa adicional solicitada |
| 14 (adicional) | Implementado em dev.14; aguardando playtest |

Próximo: **release v0.10.0**, somente após aprovação da dev.14. Escopo de 10 ampliado pelo usuário para lista de edições e página exclusiva; nenhum dado real migrado. A cada entrega, registrar versão-base real, mudanças, testes efetivamente executados, migrações e decisões técnicas. Guardar ZIP de cada dev.NN; não editar o ZIP anterior. O usuário aprova, reprova ou pede correção (ex.: `dev.01.1`) antes de avançar.


### [x] 11 — Etapa adicional solicitada: cadastros e ordenação (`feat/management-metadata-and-player-sort`)

Nacionalidade de árbitros, contrato restante de jogadores, cadastro de treinadores, mesa mandante–visitante e ordenação configurável de jogadores. Esquema 11, migração e regressão. Nenhuma automação de gestão ou mudança de regra esportiva. Aguardar aprovação da dev.11.

### [x] 12 — Etapa adicional solicitada: filtros de origem (`feat/player-origin-filters`)

Filtrar por nacionalidade da carta e país do clube impresso, com E/OU inclusivo, isoladamente ou em conjunto; manter busca, filtro de clube atual/agente livre e ordenação. Não alterar origens nas transferências nem automatizar contratação. Esquema 11 preservado. Relatório `../VALIDACAO_DEV_12.md`. Aguardar aprovação da dev.12.


### [x] 13 — Etapa adicional solicitada: home e treinador-jogador (`feat/coach-home-and-player`)

Home dos treinadores, filtro nacionalidade, ficha de jogador vinculada com atributos fixos 0 e sem mapas. Sem alterar motor ou regras de resolução de pênaltis; ausência de mapa permanece impeditiva. Identidade e histórico preservados; esquema 11. Relatório `../VALIDACAO_DEV_13.md`. Aguardar aprovação da dev.13.


### [x] 14 — Etapa adicional solicitada: contrato até (`feat/contract-until-year`)

Substituir duração em semanas pelo último ano vigente inclusive, sem conversão (campanha com campo anterior vazio). Migração SQLite e backups JSON esquema 12, leitura 1–12. Sem automação financeira, contratual ou esportiva. Relatório `../VALIDACAO_DEV_14.md`. Aguardar aprovação da dev.14.
