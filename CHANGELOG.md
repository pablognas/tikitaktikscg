# Changelog — desenvolvimento v0.10

## v0.10.0-dev.14 — feat/contract-until-year

- Substitui `contract_weeks` por `contract_until` (último ano inclusive, inteiro 1–9999 ou nulo) nos modelos de jogador/transferência, interface e persistência.
- Migração direta e importação de backups antigos sem inferir conversão de semanas; preserva snapshots esportivos e vínculos de treinador-jogador. JSON esquema 12, leitura 1–12; merge legado sem o novo campo preserva o ano atual.
- Sem automação de vencimentos, gestão econômica ou alteração do motor. Relatório `docs/VALIDACAO_DEV_14.md`. Aguardando playtest.

## v0.10.0-dev.13 — feat/coach-home-and-player

- Home de treinadores, filtro de nacionalidade, links das homes dos clubes e jogadores vinculados, carreira como atleta com filtros simultâneos.
- Ficha vinculada, habilitável/desabilitável, posição configurável, DEF/CTRL/ATK/OVR zero, sem mapas de pênaltis, sem carta ou contrato. Identidade estável, sincronização de dados e clube, condições e escalação normais; histórico preservado.
- Importação valida integridade do vínculo; schema 11 inalterado. Motor e regras de pênalti inalterados: ausência de mapa impede resolução, não implica erro/gol automático. Relatório `docs/VALIDACAO_DEV_13.md`; aguardar playtest.

## v0.10.0-dev.12 — feat/player-origin-filters

- Filtros independentes de nacionalidade da carta e país do clube impresso, combináveis por E/OU inclusivo; opções dinâmicas e colunas de origem no cadastro geral.
- Compatíveis com busca, clube atual/agentes livres e ordenação. Campos desconhecidos não satisfazem critérios ativos; sem inferências nem automação de elegibilidade.
- API `GET /players` aceita `nationality`, `printed_country`, `origin_operator=and|or`. Esquema 11 preservado. Relatório `docs/VALIDACAO_DEV_12.md`. Aguardando playtest.

## v0.10.0-dev.11 — feat/management-metadata-and-player-sort

- Nacionalidade dos árbitros; contrato restante dos jogadores em semanas; novo cadastro de treinadores (nome, nacionalidade, formação favorita, moral inteira, clube opcional).
- Mesa na ordem mandante–visitante, sem alteração do motor. Ordenação por posição, atributo ou ambos, no cadastro, home de clube e escalações.
- SQLite aditivo e JSON esquema 11, com compatibilidade de leitura 1–10; campos legados desconhecidos e proteção de metadados no merge. Treinadores incluídos em backups e exportações parciais.
- 145 testes aprovados, mais migração sintética a partir da dev.10 original. Relatório `docs/VALIDACAO_DEV_11.md`. Aguardando playtest antes da release.

## v0.10.0-dev.10 — refactor/competition-release

- Lista compacta de edições com temporada, status, inscritos e campeão; seleção abre rota exclusiva, com retorno à lista. Ordem natural decrescente das temporadas. Atalhos de clubes e resultados vinculados levam à edição específica.
- Sem novas tabelas ou campos, esquema 10 preservado. API e exportação atualizadas apenas quanto à versão. Nenhum dado real de Englaland inserido.
- Consolidação: migração de bancos sintéticos produzidos pelos ZIPs originais dev.12 (v0.9) e dev.09 (v0.10), abertura direta, JSON/SQLite, retomada, cenário integrado de múltiplas temporadas, round-trip. Guia de migração/rollback e limitações.
- Testes de navegador anteriores adaptados somente à nova rota; teste adicional para isolamento, chamadas de classificação, retorno, edição, exclusão, proteção, rota inválida e atalhos. Relatório `docs/VALIDACAO_DEV_10.md`. Aguardando aprovação antes de publicar `0.10.0`.

## v0.10.0-dev.09 — feat/head-to-head

- Página canônica por par de clubes, acessível pelas duas homes; seletor inclui adversários sem histórico.
- Filtros simultâneos de competição, temporada e mando; tabela comparativa, vitórias/empates/derrotas, gols, cartões com cobertura, vitórias na disputa separadas, aproveitamento de referência 3–1–0, maiores vitórias, últimos cinco e invencibilidade quando cronologia confiável.
- `head_to_head.py` e rota read-only `GET /head-to-head/{first}/{second}`; usa histórico oficial e funções existentes, sem agregados persistidos nem nova tabela. Sem alteração do esquema JSON 10.
- Testes de API e navegador, regressão e verificação de compatibilidade documentados em `docs/VALIDACAO_DEV_09.md`; aguardando playtest. Commit 10 não iniciado.

## v0.10.0-dev.08 — feat/club-home

- Home de clubes por link na listagem; perfil editável com cores, estádio e caixa manual em centésimos de XL. Elenco atual, títulos, inscrições, agenda, histórico e indicadores coletivos/individuais por competição.
- Home de jogadores por ID, incluindo perfil histórico após exclusão quando há resultado; carreira filtrável simultaneamente por clube/competição, totais e registros por clube/competição. Sem vínculo automático de nomes livres.
- Resultados manuais aceitam entradas confirmadas e gols sofridos por goleiro; finalização captura metadados a partir do motor sem mudar o motor. Preserva dados quando excluir partida, distingue reservas relacionados de participantes efetivos, WO e disputa separados de atribuição individual.
- `profiles.py`, endpoints read-only `/teams/{tid}/home`, `/players/{pid}/home`; campos novos opcionais em `teams`/`results`, migração idempotente, backups JSON esquema 10 (1–9 legados aceitos), SQLite e merge sem perda de campos novos omitidos por exportação antiga.
- Sete testes novos (seis API, um navegador); regressão e migração real sintética documentadas em `docs/VALIDACAO_DEV_08.md`. Sem página de confronto direto ou automação econômica; aguardando playtest.

## v0.10.0-dev.07 — feat/club-honours

- Homologação explícita de campeão, sugestão pela tabela e justificativa quando não houver líder isolado com jogos ou houver escolha diferente; bloqueio de confrontos pendentes.
- Títulos históricos com nome livre ou vínculos, edição/correção confirmada, deduplicação, reabertura com retirada de homologação e reutilização do ID na reconfirmação.
- Proteção de resultados, agenda, participantes, grupos e regras de edições encerradas; validação também na importação. Nova tabela `honours`, JSON esquema 9 e leitura 1–8.
- Interface em Competições; exportação parcial e backups completos. Sem mudanças no motor ou Commit 08. 126 testes aprovados (120 anteriores + 6 novos); validação em `docs/VALIDACAO_DEV_07.md`.

## v0.10.0-dev.06 — feat/competition-standings

- Classificação automática geral, por grupo e sem grupo: PTS/J/V/E/D/GP/GC/SG/CA/CV/Últ.5, inclusive clubes sem jogos; agregados únicos por participação.
- Fonte exclusiva de resultados oficiais; correções/exclusões e mudança de pontos recalculam sem deltas. WO oficial, disputa separada; movimentação de grupo não apaga dados.
- Critérios configuráveis de desempate; confronto direto por minitabela com cobertura balanceada, cartões incompletos sinalizados e empates esportivos preservados. Retrospecto cronológico com indicação de lacunas.
- Nova rota `GET /editions/{eid}/standings`; migração aditiva do JSON de edições, backup JSON esquema 8 (leitura 1–7). Sem novas tabelas, sem alteração no motor.
- Validação em `docs/VALIDACAO_DEV_06.md`. Entrega para playtest, sem Commit 07.

## v0.10.0-dev.05 — feat/competition-match-integration

- Jogar confronto por ID, mandos fixos, preparação/retomada pelo fluxo existente e cancelamento que libera a agenda.
- Histórico único de resultados manuais e jogados: snapshots de placares, gols, cartões, advertências, árbitro e escalações iniciais; finalização e efeitos físicos na mesma transação. WO e disputa separados.
- Partidas encerradas antigas/avulsas incorporadas com IDs estáveis, vinculação explícita sem reaplicar desgaste, proteção contra conflito e substituição manual somente com confirmação. Excluir motor preserva resultado desvinculado; correções administrativas confirmadas.
- Índices únicos e validação cruzada, migração aditiva, JSON esquema 7 (leitura 1–6), restauração SQLite e prévia de resultados derivados.
- 114 testes aprovados (108 anteriores + 6 novos), validação em `docs/VALIDACAO_DEV_05.md`; entrega para playtest, sem Commit 06.

## v0.10.0-dev.04.1 — complemento de feat/historical-results

- Escalações históricas opcionais por mandante/visitante, titulares/reservas, com nomes livres ou IDs opcionais de jogadores cadastrados; preservação de snapshots, listas parciais, distinção entre desconhecido e vazio, validação de duplicidades.
- Inclusão, consulta e correção no formulário/histórico de resultados existentes, sem alterar elencos ou condições físicas; eventos continuam independentes das listas.
- Migração do JSON de resultados sem nova tabela; backup JSON esquema 6 com leitura 1–5 e SQLite compatível. Rollback por backup pré-migração.
- 108 testes aprovados (104 anteriores + 4 novos) e relatório `docs/VALIDACAO_DEV_04_1.md`; aguarda aprovação, sem início do Commit 05.

## v0.10.0-dev.04 — feat/historical-results

- Resultados manuais independentes do motor, vinculados a confronto/edição ou avulsos, incluindo amistosos; placar oficial, campo, regulamentar, disputa e WO separados. Correção e exclusão com confirmação e proteção de dependências.
- Gols, gols contra, amarelos, vermelhos e advertências por atleta, equipe histórica, minuto opcional, nome preservado e observações; seleção de cadastro ou nome livre. Totais de cartões opcionais, sem confundir desconhecido com zero; contagem explícita a partir de eventos completos.
- Histórico manual na tela Partidas e histórico e placar/estado concluído na agenda. Sem efeitos físicos, suspensões automáticas ou integração com o motor.
- Tabela `results`, migração aditiva, JSON esquema 5 e leitura dos esquemas 1–4, SQLite legado, exportação parcial, rollback e validação de referências.
- 104 testes aprovados (97 anteriores + 7 novos), com logs e relatório `docs/VALIDACAO_DEV_04.md`. Entrega para playtest, aguardando aprovação.

## v0.10.0-dev.03 — feat/manual-fixtures

- Cadastro manual de confrontos por edição, inclusive intergrupos e pares repetidos; rodada, semana, data, observações e situação opcionais/configuráveis conforme modelo.
- Consulta, filtros, edição de mando, cancelamento/reagendamento e exclusão explícita. Proteção de inscrições vinculadas; nenhuma criação automática de partida ou agenda.
- Tabela `fixtures` com chaves estrangeiras compostas para participantes da mesma edição; backup JSON esquema 4, leitura dos esquemas 1–3 e SQLite anteriores.
- Interface e testes específicos; documentação de validação em `docs/VALIDACAO_DEV_03.md`. Entrega para playtest, aguardando aprovação.

## v0.10.0-dev.02 — feat/competition-groups

- Grupos por edição, nomes únicos sem distinção de caixa, ordem visual editável, inscrições inicialmente sem grupo e movimentação manual preservando ID de participação.
- Histórico persistido de origem/destino, sequência e momento do registro; grupo atual derivado da última movimentação. Sem alteração de pontuação, partidas, regras do motor ou geração de confrontos.
- Exclusão bloqueada para grupos/participações com histórico; edição protegida se houver grupos.
- Duas novas tabelas SQLite aditivas, JSON esquema 3, leitura dos esquemas 1/2 e SQLite legados, validação de cadeia de movimentos, backup e rollback.
- Interface de grupos e histórico, exportação e importação das categorias novas. Testes e validação em `docs/VALIDACAO_DEV_02.md`. Entrega para playtest, aguardando aprovação.

## v0.10.0-dev.01 — feat/competition-editor

- Cadastro de competições reutilizáveis e edições por temporada, com configuração inteira não negativa de pontos (default 3–1–0).
- Participantes vinculados a equipes existentes; seleção manual, identidade estável por edição/equipe e proteção de dependências em exclusões.
- Novas tabelas SQLite aditivas; exportação administrativa JSON esquema 2 e SQLite, importação completa e parcial com leitura de backups legados. Merge preserva registros não presentes; replace integral exige confirmação e backup prévio.
- Tela Competições e categorias de dados integradas ao menu existente. Nenhuma geração de partidas, grupos, classificação ou associação histórica por nome.
- Regressão e validação específicas registradas em `docs/VALIDACAO_DEV_01.md`. Entrega para playtest, aguardando aprovação.

## v0.9.0-dev.12 — feat/penalty-shootout

- Disputa de pênaltis opcional, independente da opção de prorrogação, em caso de empate. Cinco cobranças alternadas, encerramento antecipado, séries de desempate e rotação de atletas em campo. Regra em teste.
- Sorteio persistido, equalização do número de cobradores por escolha da equipe maior e mapas de 4 × 6, reutilizando a resolução do pênalti em jogo. Sem desgaste ou alteração do placar em campo.
- Interface com mapas, paginação, placar e vencedor separados; histórico e súmulas TXT/JSON atualizados.
- Importação e exportação de disputas em andamento, sem migração SQLite.
- Quatro novos testes da API e um novo teste de interface. 78 testes aprovados em execuções separadas; validação completa da disputa pela API e primeira cobrança na interface.

## v0.9.0-dev.11 — feat/extra-time

- Prorrogação opcional de quatro rodadas (2+2), calendário configurável, sorteio de posse e reorganização no início de cada tempo extra. Regra em teste.
- Continuidade de zonas, condições, disciplina e substituições; desgaste coletivo nas quatro rodadas. Sem gol de ouro.
- Placar regulamentar e eventos de transição na súmula; mesa com 14 minutos-base quando houver prorrogação.
- Importação e exportação dos novos estados, sem migração SQLite. Disputa de pênaltis reservada ao Commit 12.
- Quatro novos testes da API e um novo teste de interface. Validação em execuções separadas: 65 testes da API e 8 de interface aprovados.

## v0.9.0-dev.10.1 — fix/keeper-possession-actions

- Ações válidas centralizadas no motor e consumidas pela interface: ATK/CTRL com posse, DEF/CTRL sem posse, inclusive goleiro ativo.
- Ações e valores ajustados explícitos na etapa de escolha; Defesa permanente identificada como valor no gol.
- Sem alterações nas regras de desgaste, redutores, pênaltis ou banco.

## v0.9.0-dev.10 — feat/goalkeeper-active-player

- Goleiro atual selecionável no duelo e na cobrança, fora da mão, com defesa sempre disponível. Redutor de função de linha no duelo e desgaste por intervenção.
- Mapa de cobrança do goleiro disponível durante reorganização e escolha do cobrador, preservando seleção de três cartas.
- Expulsão do goleiro: WO abaixo de sete; caso contrário, reposição por jogador da mão, recomposição da mão e registro na súmula; nenhuma entrada de reserva. Interpretação operacional em teste.
- Marcador `keeper_rules_version` preserva jogos iniciados anteriores. Importação de estados novos e compatibilidade SQLite, sem migração.
- 67 testes aprovados (60 API e 7 interface) em seis execuções separadas; seis novos testes da API e um de interface. Atualização do teste de layout para aceitar a quarta opção. Chromium via ponte com a API real.

## v0.9.0-dev.09 — feat/random-kickoff

- Escolha manual ou sorteio da posse inicial no início efetivo do jogo. Resultado persistido e registrado na súmula web/TXT/JSON.
- Segundo tempo manual ou oposto à posse inicial; sugestão automática da segunda opção no formulário quando selecionado Sortear.
- Importação de JSON e SQLite com configuração pendente no rascunho e valores resolvidos em partidas iniciadas. Sem migração de banco.
- 60 testes aprovados em cinco execuções separadas (54 API e 6 de interface); quatro novos de API e um novo de interface.

## v0.9.0-dev.08 — refactor/widescreen-match-layout

- Mesa horizontal com equipes lado a lado, placar compacto, goleiros e atletas ativos, mão e ações abaixo, súmula independente à direita.
- Mãos maiores paginadas de quatro em quatro, com seleção persistente; mapas de pênaltis e consulta de reservas disponíveis.
- Desktop prioriza ausência de rolagem da página; fallback responsivo sem corte de conteúdo para telas menores ou conteúdo excepcional.
- 55 testes aprovados em quatro execuções separadas, inclusive o novo teste Chromium com API real via ponte. Sem migração ou alteração esportiva.

## v0.9.0-dev.07 — feat/collapsible-sidebar

- Botão Mostrar/Ocultar menu no cabeçalho, acessível por teclado e em telas estreitas.
- Recolhe a coluna lateral e preserva a seleção em andamento, sem recarregar a mesa nem consultar a API.
- Preferência local ao navegador, com fallback caso o armazenamento esteja indisponível.
- Sem migração ou alteração do motor; horizontalização interna reservada ao Commit 08.
- 54 testes aprovados em execuções separadas (50 API, 3 interface anteriores, 1 novo); a execução conjunta não concluiu. A preferência foi testada com armazenamento simulado, devido ao bloqueio de navegação HTTP.

## v0.9.0-dev.06 — feat/report-lineups

- Escalações iniciais nas súmulas TXT, JSON e web: goleiro, linha e reservas, com nomes e posições históricas.
- Usa snapshots existentes, preserva a escalação após substituições, exclusões e transferências; não expõe ordem do deck.
- Sem migração ou alteração do motor; rascunhos e cancelamentos pré-jogo não possuem escalação efetiva.
- 53 testes aprovados em duas execuções (52 da suíte e 1 novo teste Chromium).

## v0.9.0-dev.05 — feat/interactive-lineup

- Listas dinâmicas de titulares, reservas e não relacionados nas duas telas de escalação.
- Dropdown e arrastar e soltar pelo cabeçalho; atribuição explícita da função de goleiro.
- Contadores, avisos de quantidades inválidas e preservação dos atributos e condições durante movimentações.
- Preserva ordenação por posição dentro das listas e ordem interna das escalações salvas.
- Sem migração, alterações no motor ou antecipação de outros commits.
- 49 testes aprovados (48 de referência + 1 novo teste Chromium); teste anterior adaptado à ordenação por grupo.

## v0.9.0-dev.04 — feat/lineup-player-attributes

- Colunas de DEF, CTRL, ATK e OVR na escalação padrão e preparação, com prévia ajustada em tempo real e condições E/L/R no resumo.
- Prévia de improvisação e condições desconhecidas/inválidas; OVR impresso preservado.
- Sem migração ou alteração no motor de partidas; mantém listas e ordem das escalações.
- 47 testes de regressão + 1 teste automatizado de interface Chromium aprovados.

## v0.9.0-dev.03 — feat/player-position-sort

- Ordenação por posição impressa GOL → DEF → MEI → ATA e nome na API e nas telas de elenco e escalação.
- Resumo da preparação também ordenado por grupo; escalações salvas mantêm a ordem interna.
- Sem migração ou alteração do motor de partidas.
- 47 testes aprovados (44 regressão + 3 novos); telas de elenco e escalação verificadas no Chromium.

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
