# Tiki-Taktiks Card Game — Interface / API v0.10.0-dev.14

**Protótipo de PLAYTEST.** Motor de edição e motor de partidas independentes, coordenados pela API global. Não altera os documentos do projeto nem importa automaticamente regras da gestão de 1872 ou do Futebol XL posicional.

## v0.10.0-dev.14 — Contrato até (ano)

**PLAYTEST.** Base dev.13. O campo administrativo `contract_weeks` foi substituído por `contract_until`: último ano de vigência inclusive (inteiro estrito de 1 a 9999 ou `null`). Cadastro, edição, listagem, home do jogador, elenco na home do clube e transferência usam **Contrato até**. Na transferência para outro clube, informe o novo ano se conhecido; omissão limpa o vínculo anterior. A transferência para agente livre não admite ano de contrato e limpa o campo. A ficha de treinador-jogador permanece sem contrato de jogador. Não há data global, redução automática, vencimento/dispensa automáticos nem cálculo de salários, compensação ou solidariedade. Esta alteração substitui a representação administrativa anterior; não altera o regulamento da gestão.

**API:** `POST /players`, `PATCH /players/{pid}` e `POST /players/{pid}/transfer` aceitam `contract_until` opcional; o antigo campo não é aceito nessas operações. Exemplo de edição: `{"contract_until":1874}`. Transferências novas guardam o novo campo no registro administrativo.

**Migração:** o usuário informou que todos os contratos em semanas da campanha estão vazios. Na abertura do SQLite, remove-se `contract_weeks` dos cadastros e registros de transferências em que existia, com `contract_until=null` quando não há ano. Não há conversão de eventuais semanas não nulas; use o backup anterior se precisar consultá-las. Snapshots de partidas permanecem intactos e a leitura/validação de backups aceita seus campos antigos. O formato JSON passa ao **esquema 12**, com leitura 1–12; mesclar backup de jogador sem o novo campo preserva um ano já registrado. Substituição integral por backup legado inicializa os anos como desconhecidos. Nenhuma tabela nova é necessária (dados de jogadores/transferências são objetos JSON persistidos no SQLite). Encerre dev.13, faça backup de `data/tiki.sqlite3`, copie o banco para a instalação dev.14 e execute `python main.py`. Para rollback, restaure o backup pré-migração na dev.13. Relatório `docs/VALIDACAO_DEV_14.md`.

## v0.10.0-dev.13 — Commit adicional: home e treinador-jogador

**PLAYTEST.** Base exata dev.12. No menu **Treinadores**, selecione a nacionalidade (países já cadastrados, igualdade NFC, sem distinção de caixa e espaços externos; nenhuma equivalência entre idiomas). Clique no nome do treinador para abrir `#coach/<id>`; a home do clube também possui links. A home reúne dados administrativos editáveis (nome, nacionalidade, formação favorita, moral e clube atual) e a carreira **como jogador** (quando registrada), com filtros simultâneos por clube/competição. Não atribui ao técnico vitórias ou títulos de partidas que ele possa ter dirigido: o histórico de técnicos por partida ainda não existe.

**Treinador-jogador:** na home, clique em **Habilitar como jogador** depois de vinculá-lo a um clube, e escolha a posição de origem GOL/DEF/MEI/ATA (padrão MEI; não é inferida da formação). A ficha vinculada aparece no elenco, na escalação padrão e na preparação da partida. É possível utilizá-la como titular, goleiro ou reserva conforme as regras normais; DEF/CTRL/ATK/OVR fixos em 0, sem mapas de cobrança/defesa (`null`), sem clube impresso ou contrato de jogador. Condição física inicialmente desconhecida, editável no perfil ou na preparação; desgaste, lesão, risco, redutor de posição e regras normais continuam valendo. Não são criadas cartas de origem ou efeitos de moral/tática/finanças. Como o motor bloqueia penalidades sem mapa, o treinador não pode cobrá-las e, se estiver no gol, não se pode resolver a cobrança adversária sem cobertura. Uma disputa pode ficar impedida se a cobrança do treinador se tornar obrigatória. Não se introduziu gol automático, erro automático nem dispensa do ciclo de cobranças; evite essas situações até definir regra específica.

A ficha usa ID estável `coach:<id do treinador>`, sem duplicar jogador ao habilitar novamente. Alterações de nome/nacionalidade e clube são sincronizadas. A mudança de clube usa a movimentação administrativa de jogador, sem taxas, limpa referências de rascunhos e ajusta/invalida escalações padrão conforme necessário. Sem clube, a ficha já habilitada permanece registrada, indisponível para escalação e excluída da consulta de agentes livres. Não se transfere/exclui/edita atributos da ficha pela API comum; apenas condição física pode ser editada nela. Para desativar, use a home: remove o cadastro ativo e ajusta escalações/rascunhos, preserva resultados. Reativação reutiliza o ID mas requer definir novamente condição física. Excluir o treinador também desativa a ficha, preservando resultados e perfil histórico do atleta; não reescreve súmulas. Alterações/desativação/exclusão de treinador com ficha em clube com partida ativa são bloqueadas pela trava administrativa. A ficha não é um contrato de jogador nem um agente livre comercializável.

**API:** `GET /coaches?nationality=Englaland`, `GET /coaches/{cid}/home?team_id=...&competition=...`, `PUT /coaches/{cid}/player` com `{"position":"MEI"}`, `DELETE /coaches/{cid}/player`. Perfil retorna `coach`, `player` (ou null) e `career`, com estrutura de estatísticas de jogador. Não há novas tabelas ou campos: esquema SQLite/JSON 11 preservado, leitura 1–11. Importações verificam vínculo, atributos zero e ausência de mapas/contratos; exportações parciais de jogadores vinculados exigem o treinador correspondente no destino. Prefira backup integral. Versões antigas não reconhecem a semântica de `coach:`; rollback somente com backup anterior à dev.13, mesmo com esquema numérico igual. Encerre dev.12, faça backup de `data/tiki.sqlite3`, extraia dev.13 em pasta separada, copie o banco e execute `python main.py`. Treinadores existentes não recebem ficha automaticamente. Relatório `docs/VALIDACAO_DEV_13.md`.

## v0.10.0-dev.12 — Commit adicional: filtros de origem dos jogadores

**PLAYTEST.** Base exata dev.11. Na tela **Jogadores**, selecione o país de origem do jogador (`nationality`, nacionalidade da carta) e/ou o país do clube impresso (`printed_country`), independentemente do clube atual. As listas de países são extraídas dos campos já registrados, separadamente. As duas origens também aparecem na tabela. Com os dois países selecionados, escolha **E** (ambos os critérios) ou **OU** (pelo menos um, inclusive ambos). Com apenas um país selecionado, o operador não interfere; sem países, não se aplica filtro geográfico. O padrão é E. Valores desconhecidos não satisfazem um critério ativo; não impedem a correspondência pelo outro critério em OU. A igualdade ignora caixa, espaços externos e diferenças de composição Unicode, sem inferir equivalências entre grafias/idiomas/países. Não usa o país do clube atual como substituto. Os filtros de nome, clube atual/agente livre e a ordenação anterior continuam independentes; o resultado deve satisfazer os filtros não geográficos além da expressão E/OU. Os filtros de origem ficam na sessão do frontend enquanto as opções existirem; não são armazenados no banco. Ao cadastrar a partir da lista, o clube atual selecionado pré-preenche o formulário, não os países da carta.

**API:** `GET /players?nationality=Brasil&printed_country=Inglaterra&origin_operator=or&free=true&sort_by=ovr&group_position=false`. `origin_operator=and|or` (padrão `and`); parâmetros vazios ou omitidos são inativos; operador inválido retorna 422. `team_id`, `free`, `sort_by` e `group_position` mantêm a semântica anterior. Filtrar é uma consulta, não uma validação automática de contratação. Transferências mantêm as origens já registradas. Nenhuma regra esportiva ou econômica alterada.

**Compatibilidade:** esquema SQLite/JSON 11 inalterado, leitura de backups 1–11. Encerre dev.11, faça backup do banco, extraia dev.12 separadamente, copie o banco para `data/tiki.sqlite3` (ou configure `TIKI_DB`) e execute `python main.py`. Rollback seguro com o backup pré-atualização na dev.11. Relatório `docs/VALIDACAO_DEV_12.md`. Aguardar aprovação antes da versão estável.

## v0.10.0-dev.11 — Commit adicional: cadastros e ordenação

**PLAYTEST.** Base exata dev.10; etapa adicional solicitada antes da release. Nenhuma regra de partida alterada.

- **Árbitros:** nacionalidade opcional (`nationality`); editar no cadastro. Registros legados ficam desconhecidos; os snapshots das partidas antigas não são reescritos.
- **Jogadores:** contrato restante em semanas (`contract_weeks`, inteiro não negativo ou `null`), editável no cadastro e exibido na listagem, home individual e elenco do clube. Vazio = desconhecido; zero = zero semanas restantes. Não há calendário automático, vencimento automático ou cálculo de salários. Ao transferir, informar nova duração se conhecida; omissão limpa o valor anterior, e passagem a agente livre limpa o contrato. Não altera contratos históricos da gestão externa.
- **Treinadores:** menu próprio para criar, editar e excluir; nome, nacionalidade e formação favorita (texto livre obrigatório), moral inteira sem faixa esportiva imposta, clube atual opcional. Permite mais de um treinador por clube e sem clube. A home do clube mostra seus treinadores. Sem efeito tático, financeiro ou de moral sobre partidas.
- **Mesa:** mandante à esquerda (ou primeiro na disposição vertical), visitante à direita, na mesma ordem do placar. A posse, o turno, os botões de ação e a privacidade permanecem independentes da disposição visual.
- **Ordenação:** cadastro de jogadores, elenco da home do clube e listas de escalação. Escolha Posição, DEF, CTRL, ATK ou OVR. Com um atributo, marque Agrupar por posição para manter GOL–DEF–MEI–ATA; desmarque para ordenar todo o conjunto. Atributos em ordem decrescente, desconhecidos no fim de cada conjunto, empate por nome/ID. Preferências na sessão da página; não mudam as escalações já gravadas, a composição ou o deck. Ordenação usa atributos impressos, não os ajustados.
- **API:** `GET /players?sort_by=defense|ctrl|atk|ovr&group_position=true|false` (padrão sem atributo, agrupamento por posição); `GET/POST /coaches`, `GET/PATCH/DELETE /coaches/{cid}`. Atributos novos nos modelos de árbitro e jogador; transferência aceita `contract_weeks` opcional. Exportação por categoria `coaches` e backup completo.
- **Migração:** SQLite cria `coaches` e completa os campos novos ausentes com `null`. JSON esquema **11**, leitura 1–11; merge de backup legado sem novos campos preserva os valores atuais; restauração integral substitui a campanha (inclusive treinadores), com confirmação e cópia automática. Encerre dev.10, faça backup de `data/tiki.sqlite3` (ou `TIKI_DB`), copie para a instalação dev.11 e execute `python main.py`. Rollback: restaure a cópia anterior na dev.10. Validação: `docs/VALIDACAO_DEV_11.md`.

## v0.10.0-dev.10 — Commit 10: consolidação e navegação por edição

**PLAYTEST / candidato à release.** Base exata dev.09 aprovada. Último commit do roadmap; versão estável `0.10.0` só após aprovação explícita. Nenhuma regra esportiva nova, nem importação de dados reais da campanha.

- **Competições → Abrir edições:** lista compacta (ordem natural decrescente do texto da temporada), com situação, total de inscritos e campeão homologado. Criar edição mantém o usuário na lista; selecione a temporada ou **Abrir edição** para entrar.
- **Página própria:** `#competitions/<competition_id>/<edition_id>`, com classificação, pontos, desempates, homologação, grupos e confrontos apenas daquela edição. **Voltar às edições** retorna à lista. `#competitions/<competition_id>` continua válido como lista; identificador inexistente ou de outra competição não abre dados de uma edição indevida. Excluir edição vazia retorna à lista; edições protegidas mantêm as restrições existentes.
- Links de inscrições, títulos vinculados e agenda da home dos clubes levam à edição exata; o detalhe de resultado vinculado oferece retorno à edição. Títulos sem edição vinculada continuam levando à competição, quando cadastrada. A lista não consulta classificações de todas as temporadas; somente a página escolhida consulta seu endpoint. A carga global administrativa inicial permanece (não é paginação de banco).
- API, motor, histórico, perfis, classificação, títulos, retrospectos e persistência mantêm o funcionamento anterior. O formato JSON continua esquema **10**; leitura 1–10, SQLite legado e atual. A API e a exportação identificam a versão `0.10.0-dev.10`.
- Guia de migração, rollback e limitações: `docs/MIGRACAO_E_RELEASE_V010.md`. Testes e logs: `docs/VALIDACAO_DEV_10.md`, `docs/test-logs/dev10/`.

As seções de versões abaixo são históricas; suas descrições de interface e status podem ter sido substituídas.

## v0.10.0-dev.09 — Commit 09: retrospectos entre clubes

**PLAYTEST / implementação administrativa.** Base exata: dev.08 aprovada. Nenhuma regra esportiva alterada; não há geração de confrontos, dados reais inseridos ou automação econômica. Commit 10 não iniciado. As seções anteriores de versão abaixo são históricas.

### Uso

- **Equipes → Home do clube → Retrospectos entre clubes**: abra o link de um adversário já enfrentado (contagem respeita o filtro da home) ou selecione qualquer outro clube, mesmo sem jogos. O par possui uma única URL canônica `#h2h/<id menor>/<id maior>`. A ordem dos clubes na página é estável por ID, não pelo clube de origem. Ambos os links das homes levam à mesma página. Abra os detalhes de qualquer resultado ou volte às homes pelos nomes dos clubes.
- Filtros independentes por **Competição**, **Temporada** e **Mando**; as três condições são combinadas por interseção. O mando identifica a equipe efetivamente registrada como mandante (não infere campo neutro). Os filtros da comparação são próprios, inicialmente gerais, lembrados por par durante a sessão da interface. Limpar filtros retorna ao agregado geral. Opções abrangem todo o histórico do par, inclusive combinações vazias.
- Comparação: J, V/E/D, GP/GC/SG, vitórias nos pênaltis separadas, CA/CV e cobertura, percentual de vitórias, aproveitamento de referência, maior vitória por margem (todos os empates), últimos cinco jogos e invencibilidade atual/máxima quando a ordem é conhecida. O histórico exibe mandante, visitante, placar oficial, disputa de pênaltis e link de detalhes. Partidas sem resultado não contam. Nenhuma estatística é persistida; correção/exclusão é refletida na próxima consulta.

### Critérios e limitações

- Fonte exclusiva: `results`, com cronologia e identificação de competição reaproveitadas de `profiles.Context`. J/V/E/D/GP/GC seguem placar oficial (inclui WO e prorrogação); pênaltis de desempate não acrescentam gols nem convertem empate em vitória de campo. CA/CV usam total conhecido ou mínimo de eventos identificados, com cobertura de jogos conhecidos, como na classificação. Não se infere cartão desconhecido.
- Competição cadastrada (`id:<ID>`) agrega suas edições; nome histórico (`name:<nome normalizado>`) permanece separado mesmo com nome coincidente; `none` = sem competição identificada. Temporada (`season:<texto>`) usa temporada do resultado, da edição quando disponível ou ano da data civil se não houver temporada. `none` = temporada desconhecida. Filtro de mando por ID exato do mandante. Não inferir neutralidade. Jogos avulsos incluídos no geral.
- Percentual de vitórias = 100 × V/J; aproveitamento de referência = 100 × (3V+E)/(3J), independente dos pontos específicos das competições; não é pontuação oficial. Sem jogos, ambos são desconhecidos. Maior vitória por margem, inclusive WO oficial identificado.
- Últimos cinco seguem a convenção da dev.06, do mais antigo ao mais recente, excluindo registros sem ordem; cronologia mista ou ambígua é sinalizada. Invencibilidade conta V/E consecutivos sem D pelo placar oficial, apenas no recorte filtrado, não toda a carreira; retorna `null` sem jogos, sem temporada identificável ou com ordem incompleta/ambígua. Não se deduz série por instante de inserção. As partidas sem ordem ainda contam nos totais.

### API e dados

`GET /head-to-head/{first}/{second}?competition=...&season=...&home_team_id=...` retorna `pair` (IDs ordenados), `teams` (duas perspectivas com totais, cobertura e recordes), `competition_options`, `season_options`, `filters`, `results` (ordem esportiva, mandos, placares e IDs). Inverter os IDs retorna o mesmo JSON. Clubes iguais ou filtros inválidos retornam 422; clube inexistente retorna 404. Nenhuma ação de escrita ou estado secreto do motor é exposto.

O esquema SQLite e o formato JSON **10** não mudaram; apenas a versão da API/exportação passa a dev.09. Encerre dev.08, faça backup do banco (por padrão `data/tiki.sqlite3`, ou `TIKI_DB`), extraia dev.09 separadamente, copie o banco e execute `python main.py`. Para rollback seguro, restaure o backup pré-atualização na dev.08. Sem importação histórica da campanha neste commit. Validação em `docs/VALIDACAO_DEV_09.md`.

## v0.10.0-dev.08 — Commit 08: home dos clubes e dos jogadores

**PLAYTEST / implementação administrativa.** Base exata: dev.07 aprovada. Escopo ampliado expressamente pelo usuário para perfis institucionais editáveis, estatísticas individuais/coletivas por competição e carreira dos jogadores com filtros simultâneos. Não há nova regra esportiva, motor econômico, importação de fatos de Englaland ou página de retrospecto por par (Commit 09).

### Uso

- **Equipes → clique no nome do clube**. O perfil apresenta iniciais, país, cores, estádio e caixa, elenco atual ordenado GOL/DEF/MEI/ATA com atributos, títulos vigentes, participações, agenda pendente, estatísticas coletivas/individuais e histórico. Atalhos para editar perfil, escalação padrão, elenco, competição, jogar/retomar confronto e detalhes do resultado funcionam. Escolha **Editar perfil do clube** para preencher cores (até seis códigos `#RRGGBB`, inclusive por seletor visual), estádio e caixa manual em XL (até duas casas decimais, negativo permitido para registrar estados conhecidos; vazio é desconhecido). Não há movimentação automática de caixa nem vínculo retroativo de estádio a partidas.
- O filtro **Competição** vale para totais, rankings, títulos vigentes, inscrições, agenda e resultados. Elenco/dados institucionais são atuais, não estatísticas históricas. Uma competição cadastrada usa seu ID e agrega todas as suas edições. Registros históricos sem edição usam o nome livre (sem distinção de caixa/espaços externos), em categoria separada de uma competição cadastrada mesmo se o nome coincidir. Sem nome/vínculo aparece como “Sem competição identificada”, não presumidamente amistoso. Inclui amistosos e resultados avulsos no filtro geral. Alterar filtro não modifica registros.
- **Jogadores → clique no nome**, ou clique em nome com ID no elenco, ranking ou resultado histórico. Exibe dados atuais, estatísticas da carreira, totais por clube e por competição, registros individuais e nomes históricos. Os filtros **Clube da carreira** e **Competição** são independentes e combinados por interseção. Inclui clubes explicitamente conhecidos por jogos, transferências ou vínculo atual. IDs históricos preservam carreira em transferências/renomeações/exclusão; perfil de jogador excluído com resultados é consultável pelo histórico. Nomes livres não são ligados por similaridade: na home do clube formam grupos textuais sinalizados, não identificação confirmada de um atleta. Homônimos com IDs distintos continuam distintos.
- **Resultado manual / Corrigir resultado → Participação efetiva e gols sofridos por goleiro (opcionais)**: registre entradas efetivas além dos titulares e atribuições de gols sofridos aos goleiros que atuaram (inclusive 0, se conhecido). Selecione ID ou nome histórico livre. Não presuma entrada de reserva a partir da escalação. Use apenas gols efetivos em campo; não inclua WO administrativo ou disputa de desempate. Listas não informadas são desconhecidas, e listas fornecidas podem ser parciais. O motor preenche estes campos automaticamente ao finalizar, a partir das substituições, goleiros iniciais/recompostos e eventos efetivos de chute/pênalti. As informações ficam no resultado mesmo se a partida do motor for excluída. Edições encerradas conservam bloqueios de correção.

### Políticas estatísticas para playtest

- Coletivas: J/V/E/D, GP/GC/SG e jogos sem sofrer gol oficial seguem `official_score`; WO conta pelo placar oficial, prorrogação integra o placar, desempate por pênaltis permanece separado (empate nas estatísticas). Maior vitória/derrota por margem de gols, com todos os resultados empatados na margem. CA/CV: subtotal conhecido e cobertura de totais; últimos cinco seguem política de cronologia dev.06. Agenda sem resultado não conta; não somar `matches` a `results`.
- Individuais: uma participação confirmada por jogador/lado/resultado, por titularidade em jogo efetivamente registrado (não inferir para WO sem campo conhecido), entrada explícita, goleiro com atribuição ou gol/gol contra. Amarelo/vermelho/advertência isolados não comprovam entrada (podem ocorrer no banco). Reserva sem confirmação permanece relacionado, não conta em J. V/E/D individuais são os resultados oficiais da equipe nos jogos com participação confirmada. Gols contra não entram na artilharia. Cartões contam eventos por tipo (dois amarelos e vermelho são três eventos); advertência verbal separada. Gols sofridos individuais só por atribuição explícita, com quantidade de jogos de goleiro que possuem dado; sem atribuição, valor desconhecido, não zero. Não inferir goleiro pelo setor da carta nem primeira posição na lista manual. Sem minutos/substituições históricas suficientes, não inventar minutos jogados, assistências, jogos completos sem sofrer gols, etc.
- Rankings individuais por gols, jogos, cartões somados ou por tipo, gols sofridos, titularidades, entradas, gols contra, advertências, V/E/D. As contagens são conhecidas/mínimas, não necessariamente totais exaustivos; cobertura de listas/eventos aparece na home do clube, e cada registro é consultável. Um ID historicamente atribuído aos dois lados do mesmo resultado anterior não é contado duas vezes: o resultado contraditório é sinalizado e excluído da carreira até correção. Registros novos de participação/goleiro não podem atribuir o mesmo ID aos dois lados.
- Títulos retirados não são títulos vigentes. Resultado histórico sem edição conta no agregado geral, não se vincula a competição cadastrada automaticamente. Não há geração automática de confronto, titulação, disciplina, finanças ou retrospecto de dois clubes nesta etapa.

### API e persistência

- `GET /teams/{tid}/home?competition=...`: `team`, `roster`, `competition_options`, `collective`, `individuals`, `coverage`, `honours`, `participations`, `upcoming`, `results`. `GET /players/{pid}/home?team_id=...&competition=...`: perfil atual/arquivado, opções, `totals`, `by_club`, `by_competition`, resultados e `conflicting_result_ids`. Omitir filtros = geral; competição `id:<ID>`, `name:<nome normalizado>` ou `none`; filtros indisponíveis retornam 422; ID inexistente, 404. Nenhuma consulta expõe mãos/decks ou escolhas secretas.
- `POST /teams` e `PATCH /teams/{tid}` aceitam `colors` (lista de até 6 hex RGB distintos), `stadium` (texto ou `null`), `cash_cents` (inteiro estrito em centésimos de XL, ou `null`; valor absoluto até 9.007.199.254.740.991 centésimos, por segurança JS). Omitir campo em PATCH preserva o valor; `[]` limpa cores. Renomeação/edição continuam protegidas em partida ativa.
- `POST /results` e `PATCH /results/{rid}?confirm=true`: `performance` opcional, com `home`/`away`, cada lado contendo `used` (lista de `{player_id, player_name}` ou null) e `keepers` (lista de `{player_id, player_name, goals_conceded}` ou null). Soma atribuída não excede gols de campo conhecidos. IDs selecionados precisam existir, ou ser snapshots já preservados no registro. `performance=null` significa metadados ausentes/legados: se há partida do motor retida, serão enriquecidos na abertura; para deixar explicitamente desconhecido em jogo já registrado, informe `performance` com listas nulas nos dois lados. Em correção de placar de campo, ajuste as atribuições se necessário. Os placares e eventos oficiais permanecem independentes. No caso de divergência entre correção antiga e log do motor, metadados incompatíveis permanecem desconhecidos.
- Nenhuma tabela nova: campos opcionais no JSON de `teams` e `results`; `profiles.py` consulta a fonte única. Migração idempotente aplica padrões vazios/desconhecidos aos registros legados e enriquece resultados com motor retido, inclusive de edição encerrada, sem reescrever placar/escalação/eventos/homologação. Se partida já foi removida na versão anterior, não recriar dados perdidos: completar manualmente. Backups JSON esquema **10**, leitura 1–9 e SQLite anteriores. Merge de registro antigo idêntico que omite os novos campos não apaga metadados atuais; divergências explícitas continuam abortando a importação. Preview sem escrita; replace exige confirmação e backup.
- Atualização: encerre dev.07, faça backup de `data/tiki.sqlite3` (ou `TIKI_DB`), extraia dev.08 separadamente, copie o banco e execute `python main.py`. Para rollback, restaure a cópia pré-migração na dev.07. Veja `docs/VALIDACAO_DEV_08.md`.

## v0.10.0-dev.07 — Commit 07: títulos e encerramento

**PLAYTEST / implementação administrativa.** Base dev.06 aprovada. A classificação continua sendo uma consulta de resultados oficiais; não atribui títulos. Nenhuma regra esportiva substituída.

### Uso e política de correção

- Em **Competições → Abrir edições → Encerrar edição**, escolha o campeão e marque a confirmação. O líder isolado com jogos é sugerido; se não existir ou se escolher outro participante, informe justificativa. Todos os confrontos agendados precisam ter resultado oficial ou estar cancelados; partidas em preparação/andamento impedem homologação. Uma edição sem agenda pode ser encerrada mediante justificativa quando não houver líder isolado com jogos.
- Na edição encerrada, resultados, agenda, grupos, participantes, temporada e configuração da tabela ficam protegidos. As consultas e súmulas permanecem disponíveis. A exclusão de uma partida encerrada do motor continua preservando o resultado oficial e não altera a homologação. Para corrigir resultados ou regras da edição, use **Reabrir edição**, com confirmação da retirada do título. O registro fica marcado como retirado; não é um título vigente. Reconfirmar reutiliza o mesmo ID e registra a nova homologação (mantém apenas a última homologação, não um diário completo de revisões).
- Na tela principal de **Competições → Títulos históricos**, registre clube campeão, competição e temporada, com nome livre ou seleção de competição/edição existente, e observações opcionais. Não é preciso recriar uma copa ou partidas antigas. Um título manual não encerra uma edição. Correções/exclusões exigem confirmação. Para um título homologado, reabra antes; se quiser eliminar o registro retirado, exclua-o explicitamente nessa lista.
- Um título por competição e temporada: ID de competição quando conhecido; se algum registro não tiver ID, nome histórico normalizado (espaços/maiúsculas) e temporada identificam possível coincidência. Na confirmação, o título manual correspondente do mesmo campeão é reutilizado; se divergir, corrija-o primeiro. Não inferimos equivalências entre nomes históricos diferentes ou competições distintas com IDs próprios. A vinculação de um título a uma edição exige que o campeão esteja inscrito nela. Títulos com vínculo impedem exclusão das entidades de que dependem; título retirado deve ser excluído explicitamente antes de remover seu antigo campeão da edição, se necessário.

### API, dados e migração

`GET /honours` (filtros opcionais `team_id`, `edition_id`); `POST /honours` (201); `PATCH /honours/{hid}?confirm=true` (formulário completo); `DELETE /honours/{hid}?confirm=true`. Campos de entrada manual: `team_id`, `competition_id` e `edition_id` opcionais, `competition_name` e `season` obrigatórios se não derivados dos vínculos, `notes` opcional. `POST /editions/{eid}/close` recebe `team_id`, `confirm: true`, `notes` opcional; `POST /editions/{eid}/reopen` recebe `confirm: true`. Status e origem do título: `manual` ou `confirmed`, `withdrawn` (bool), `confirmed_at` e `reopened_at` (UTC); não são editáveis pelos endpoints manuais. Erros de conflito/edição bloqueada retornam 409. Consultar `honours` para saber se uma edição está encerrada: homologação vinculada não retirada. Não há pontuação/título duplicados. Uma nova tabela SQLite `honours` possui FKs e vínculo único por edição. A importação em merge não pode modificar uma edição já encerrada. Restauração completa continua exigindo confirmação e backup prévio.

Encerre dev.06, faça backup de `data/tiki.sqlite3` (ou `TIKI_DB`), extraia dev.07 em pasta separada, copie o banco e execute `python main.py`. A migração cria a tabela vazia sem inventar títulos, com leitura dos esquemas JSON 1–8 e exportação no esquema **9**, além de SQLite anteriores. Para voltar, restaure a cópia pré-migração em dev.06, não abra o banco atualizado na versão antiga. Consulte `docs/VALIDACAO_DEV_07.md`. Sem home de clubes, retrospectos ou economia automática nesta entrega.

## v0.10.0-dev.06 — Commit 06: classificação automática

**PLAYTEST / implementação administrativa.** Base exata: dev.05 aprovada. A classificação deriva exclusivamente de `results`, sem tabela de agregados, sem geração de confrontos e sem mudança no motor. As notas abaixo sobre versões anteriores são históricas.

### Uso

Abra **Competições → Abrir edições**. Cada edição exibe a classificação geral e, quando existirem, as tabelas por grupo e de participantes sem grupo. PTS, J, V, E, D, GP, GC, SG, CA, CV e Últ. 5 incluem todos os resultados oficiais da edição, inclusive confrontos intergrupos. Clubes sem jogos aparecem com totais zero. Mover um clube altera apenas sua posição/grupo de apresentação: os agregados da participação permanecem os mesmos. Registrar, corrigir ou excluir um resultado ou alterar a pontuação recalcula a tabela na próxima atualização da tela. O botão Atualizar refaz a consulta após alterações externas.

Em **Editar edição**, configure pontos por vitória, empate e derrota, e escolha a ordem dos seis critérios opcionais de desempate (sem repetir; espaços vazios ignorados). Pontos são sempre o primeiro critério. Padrão: pontos, vitórias, saldo, gols pró, confronto direto, menos amarelos, menos vermelhos. `tie_breakers=[]` usa apenas pontos. Posições com `=` são empates esportivos não resolvidos (ex.: 1=, 1=, 3); nome/ID serve apenas à apresentação. Nenhum campeão é atribuído automaticamente.

### Interpretações operacionais para validação

- Confronto direto: para cada bloco ainda empatado, usar minitabela de pontos configurados, saldo e gols pró somente se cada par tiver ao menos um jogo e a mesma quantidade de jogos que os demais pares. Caso contrário, ignorar esse critério no bloco e indicar por quê. Aplicar a minitabela uma única vez; não recalculá-la nos subgrupos formados por ela. Os critérios seguintes continuam válidos. Posições de cada grupo usam seus próprios blocos empatados; os totais são exatamente os da edição.
- CA/CV: somar os totais quando conhecidos, ou o mínimo identificado pelos eventos quando o total for desconhecido. Não contar advertências verbais. `≥n (x/y)` indica subtotal conhecido e cobertura de totais (x jogos com total conhecido em y disputados). Se algum clube de um bloco tem cartões incompletos para aquele tipo, omitir aquele critério no bloco; outros critérios completos ainda podem desempatar. Os dois amarelos e o vermelho efetivamente registrados por expulsão contam como eventos distintos, sem inferir sanções.
- WO usa o placar oficial; disputa de pênaltis não altera os gols nem o empate de campo; prorrogação integra o placar oficial. Jogos do motor sem resultado oficial, agendados, cancelados, partidas avulsas e outras edições não contam. Resultados oficiais manuais sem confronto, mas com edição, contam. Não somar `matches` a `results`.
- Últ. 5: usar a chave histórica da dev.04 (temporada e ordem explícita, depois semana, depois data, ID como desempate visual), mostrar do mais antigo ao mais recente. Se todos os campos de ordem do resultado faltarem, usar semana/data do confronto vinculado, se existentes. Jogos totalmente sem ordem não são incluídos no retrospecto; ainda contam nos totais. `*` marca ordem desconhecida, referências mistas ou coincidências ambíguas; não afirmar cronologia exata quando faltam dados. Corrigir a ordem no histórico para sanar a lacuna.
- Nenhum título, promoção, rebaixamento, suspensão automática, economia ou regra esportiva nova. Todas as competições do módulo continuam em pontos corridos.

### API, backup e migração

`GET /editions/{eid}/standings` devolve `edition_id`, `tie_breakers` (inclui `points`), `result_count`, `general`, `groups` e `ungrouped`. Cada visualização contém `rows` e `skipped_tiebreakers` (critério, clubes, motivo). A linha tem `team_id`, `team_name`, `participation_id`, `group_id`, `position`, `tied`, `points`, `played`, `wins`, `draws`, `losses`, `goals_for`, `goals_against`, `goal_difference`, `yellow_cards`, `red_cards`, `yellow_cards_complete_games`, `red_cards_complete_games`, `last_five` (V/E/D), `last_five_result_ids`, `chronology_unknown_games` e `chronology_incomplete`. É uma consulta de leitura; não retorna estados secretos. ID inexistente: 404.

`POST /editions` e `PATCH /editions/{eid}` aceitam `tie_breakers` (lista ordenada sem repetição, dos valores `wins`, `goal_difference`, `goals_for`, `head_to_head`, `yellow_cards`, `red_cards`). Não inclua `points` na lista enviada. Campo omitido na criação/legado usa o padrão; omitido na edição preserva configuração anterior. Integração com JSON/SQLite imediata.

Encerre dev.05, faça backup de `data/tiki.sqlite3` (ou `TIKI_DB`), extraia dev.06 em pasta separada, copie o banco e execute `python main.py`. Migração idempotente inclui apenas o campo `tie_breakers` nas edições existentes sem configuração; não cria tabelas novas nem persiste estatísticas. Backup JSON esquema **8**, leitura 1–7 e SQLite anteriores. Para rollback, restaure a cópia pré-migração em instalação dev.05; a versão anterior não conhece o novo campo. Não abra o banco atualizado na versão antiga. Consulte `docs/VALIDACAO_DEV_06.md` e `docs/test-logs/dev06/`.

## v0.10.0-dev.05 — Commit 05: integração com o motor de partidas

**PLAYTEST / implementação administrativa.** Base exata: dev.04.1 aprovada. Nenhuma regra esportiva é substituída; motor, editor e exportador de súmula continuam os mesmos. As notas das versões anteriores abaixo são históricas. Não há classificação automática neste commit.

### Jogar e consultar

Em **Competições → edição → Confrontos**, escolha **Jogar** num confronto agendado sem resultado nem partida reservada. Mandante/visitante ficam fixos; escolha o árbitro, posse inicial, calendário de minutos, reservas/substituições e prorrogação/disputa conforme o fluxo existente. Crie a preparação, confira as escalações e inicie. A agenda mostra **Em preparação** ou **Em andamento**, com Preparar/Retomar. O cancelamento da partida libera o confronto para novo jogo, resultado manual, edição ou cancelamento da agenda. Não gera resultado. Nenhum confronto ou partida é criado automaticamente pela administração de competições.

Ao encerrar, a mesma transação registra a atualização do motor, condições físicas (regra anterior) e exatamente um resultado no histórico comum. **Partidas e histórico → Resultados oficiais** reúne manuais e jogadas; a lista do motor é controle/acesso às súmulas, não uma segunda fonte estatística. O resultado contém placares oficial e em campo, regulamentar quando registrado pelo motor, WO, disputa de pênaltis separada, árbitro, gols, amarelos, vermelhos, advertências e escalações iniciais dos dois lados (titulares/reservas), com nomes históricos. Disputas de desempate não criam gols. A data, semana, temporada e nome da competição são obtidos do confronto/edição; avulsas não têm edição inferida, nem data inventada. A origem `played` diferencia a partida do motor do registro `manual`.

### Vincular partidas antigas e corrigir resultados

Partidas encerradas anteriormente são incorporadas automaticamente como resultados avulsos pelo ID da partida, inclusive na migração. A associação a uma edição nunca é deduzida de nomes, datas ou placares. Escolha **Vincular partida encerrada** na agenda e selecione a partida compatível com os mandos. A associação atualiza o mesmo resultado avulso, sem reaplicar condições físicas; repetição idêntica é idempotente. Se o confronto já tiver resultado manual, é necessário confirmar sua substituição integral (inclusive detalhes) pelo registro jogado. Um confronto com resultado jogado preservado não pode ser substituído por outro por essa ação. Não se tenta descobrir duplicidades sem associação: se uma partida antiga também foi digitada como resultado independente, revise e exclua explicitamente a duplicata manual, se for o mesmo jogo.

**Política de integridade:** enquanto a partida do motor reserva o confronto, o cadastro do confronto fica bloqueado para edição/exclusão. A associação é única; resultado manual conflitante é rejeitado. Corrigir resultado oficial exige confirmação e preserva origem, vínculo, clubes e edição do resultado associado ao motor; a correção não reescreve a súmula nem altera desgaste. Excluir uma partida encerrada remove súmula, auditoria e estado do motor, mas mantém o resultado oficial, escalações, gols e cartões, com `match_id=null`. A interface informa isso antes de confirmar. Se também quiser excluir o resultado, faça essa segunda ação explicitamente; a exclusão direta de um resultado ainda associado ao motor é bloqueada. Nenhum efeito físico é revertido.

### API e persistência

| Método | Rota | Comportamento |
|---|---|---|
| POST | `/matches` | Campo opcional `fixture_id`; os mandos enviados devem coincidir com os da agenda. Competição vem do cadastro. Sem ID, partida avulsa como antes. |
| GET | `/matches` e `/matches/{mid}` | Exibe o vínculo `fixture_id` quando existe; estados e privacidade do motor preservados. |
| PUT | `/matches/{mid}/fixture/{fid}?confirm=false` | Associa partida encerrada avulsa, retornando o resultado histórico; `confirm=true` autoriza substituir resultado manual naquele confronto. |
| GET | `/results` | Fonte comum de resultados; filtros anteriores preservados. `origin` pode ser `manual` ou `played`; `match_id` opcional. |
| PATCH / DELETE | `/results/{rid}?confirm=true` | Correções com confirmação; não permite mudar associação/origem, nem excluir resultado associado. |
| DELETE | `/matches/{mid}?version=N` | Mantém resultado histórico desvinculado, se houver. |

Não há nova tabela. `fixture_id` fica no JSON de `matches`; `match_id` e origem ficam no JSON de `results`. Dois índices únicos parciais protegem uma reserva de confronto e um resultado por partida. `results.fixture_id` continua único e referenciado por FK. A API e a restauração validam referências cruzadas, estados e mandos. O status persistido da agenda permanece `scheduled`/`cancelled`; preparação/andamento/conclusão são derivados da associação e do resultado. A API global controla a transação de finalização; `match_engine.py` não acessa SQLite.

### Migração, backup e rollback

Encerre o servidor da dev.04.1, copie `data/tiki.sqlite3` (ou o banco de `TIKI_DB`), extraia dev.05 em pasta separada, copie o banco e execute `python main.py`. Migração idempotente: cria os índices e deriva um resultado avulso por partida encerrada antiga, com ID determinístico; não toca nos registros manuais nem nos jogos ativos/cancelados, não reaplica condições físicas. Se um legado não tem escalação inicial congelada, permanece desconhecida. Backup JSON passa ao esquema **7**, com leitura dos esquemas 1–6; SQLite antigo e novo são aceitos. A prévia de importação informa `generated_results` (resultados derivados que não estavam no arquivo), sem alterar dados. Backups parciais continuam disponíveis, mas uma associação requer suas dependências: use backup integral para restaurar confrontos, partidas e resultados juntos. Não há tentativa de adivinhar correspondências históricas. Para retornar à dev.04.1, restaure a cópia anterior à migração em instalação separada; preserve também backup dev.05. Não abra um banco dev.05 na versão antiga.

Validação e limitações em `docs/VALIDACAO_DEV_05.md`, logs em `docs/test-logs/dev05/`. O próximo commit é 06 (classificação automática), somente após aprovação do usuário.

## Instalação (Python 3.10+)

Extraia o ZIP e abra o terminal dentro da pasta `tiki_taktiks_api`.

```bash
python -m venv .venv
```

Ative o ambiente: Windows PowerShell: `.\.venv\Scripts\Activate.ps1`; Linux/macOS: `source .venv/bin/activate`. Em seguida:

```bash
python -m pip install -r requirements.txt
python main.py
```

Abra http://127.0.0.1:8000/docs (Swagger: escolha o endpoint, clique em **Try it out**, informe o JSON e execute). O servidor escuta apenas no próprio computador. Para usar outro banco, configure a variável de ambiente `TIKI_DB` antes de iniciar. O SQLite padrão fica em `data/tiki.sqlite3` e é criado automaticamente. Faça backup com o servidor parado. Não há necessidade de instalar um servidor de banco de dados.

## Arquitetura

- `tiki/editor.py`: cadastro e alteração de equipes, atletas, árbitros, escalações padrão e registro de transferências administrativas.
- `tiki/match_engine.py`: máquina de estados da partida, sem acesso direto ao banco ou à API de edição.
- `tiki/api.py`: fachada HTTP, validação, preparação, controle de versões e transações; comunica os dois motores.
- `tiki/report.py`: exportação dos eventos da partida em TXT e JSON.
- `tiki/competitions.py`: cadastro de competições, edições, participantes, grupos e confrontos manuais, independente do motor de partidas.
- `tiki/statistics.py`: classificação geral e por grupo derivada dos resultados oficiais; critérios configuráveis e tratamento de dados incompletos.
- `tiki/history.py`: fonte comum de resultados oficiais, manuais e jogados; snapshots históricos, associação por ID e validação, coordenados pela API global.
- `tiki/store.py`: persistência SQLite; `teams`, `players`, `referees`, `transfers`, `matches`, `competitions`, `editions`, `participations`, `competition_groups`, `group_moves`, `fixtures`, `results`. O estado completo das partidas é armazenado em JSON; IDs de equipes/jogadores são estáveis.
- `tests/test_api.py`: testes integrados executáveis por `python -m unittest discover -s tests -v`.

O banco nasce vazio. Não foram inventados atributos de cartas nem resultados oficiais do cenário.

**Atualização v0.10:** as seções sobre versões anteriores são mantidas como histórico; os backups atuais usam esquema JSON 8, com leitura dos esquemas 1 a 7.

## Cadastro

### Equipes

`POST /teams`: `{"name":"Equipe A","country":"Englaland"}`. Guarde o `id` retornado. `GET /teams`, `GET /teams/{tid}` e `PATCH /teams/{tid}` consultam/alteram o cadastro. O elenco é obtido no detalhe da equipe.

### Atletas

`POST /players` (exemplo fictício):

```json
{
  "name": "Atleta de teste",
  "position": "ATA",
  "team_id": "ID_DA_EQUIPE",
  "atk": 86,
  "ctrl": 78,
  "defense": 49,
  "ovr": 213,
  "nationality": "Inglaterra",
  "printed_club": "Clube impresso",
  "printed_country": "Inglaterra",
  "card_ref": "colecao-numero",
  "grid_rows": 4,
  "grid_cols": 6,
  "penalty_shot": [[2, 5], [4, 6]],
  "condition": {"energy": 0, "injury": 0, "risk": 0}
}
```

Posições: `GOL`, `DEF`, `MEI`, `ATA`. O campo `penalty_shot` contém **todas as células de acerto da carta do batedor**; o campo `penalty_cover` contém todas as células defendidas pelo goleiro. Exemplo de goleiro: `"penalty_cover": [[1,1],[1,2]]`. Coordenadas são `[linha,coluna]`, começando em 1, no padrão 4×6, com formatos legados 4×8 e 6×8. O formato de coordenada única `"penalty_shot": [2,5]` continua aceito, inclusive em bancos e partidas da v0.1. Não são aceitas células repetidas no mapa de chute nem lista de chutes vazia. `null` significa desconhecido; uma cobertura vazia explícita é diferente de uma cobertura desconhecida.

**Decisão expressa do usuário nesta revisão (Card Game, REGRA EM TESTE):** escolher o cobrador, não o local da cobrança (desde dev.10, também o goleiro atual). A API sorteia uniformemente uma das células indicadas no mapa do cobrador (se houver somente uma, utiliza-a diretamente). O goleiro cobre simultaneamente todas as células de seu mapa. Se a célula sorteada estiver coberta, defesa; caso contrário, gol. Não há d20, comparação de atributos, Energia ou teste de Risco pela cobrança. Para grids antigos, o sorteio ocorre no mapa original e depois a célula é convertida para o grid 4×6 (partidas novas); as coberturas convertidas são reunidas. Esta ordem é uma escolha técnica: preserva a equiprobabilidade das células impressas, mesmo se duas convergirem na conversão. A interpretação da conversão anterior permanece em teste. Um grid ausente bloqueia a cobrança. A decisão complementa o manual experimental e não modifica o Futebol XL posicional. A condição física é opcional no cadastro, mas obrigatória antes de jogar. Energia e lesão são inteiros não negativos; risco 0 abaixo de 8 energias, de 1 a 8 a partir de 8.

`GET /players?team_id=...`, `GET /players?free=true`, `GET /players/{pid}`, `PATCH /players/{pid}`. Para mudar de equipe, não use PATCH: utilize `POST /players/{pid}/transfer` com `{"to_team_id":"ID_DESTINO","reason":"Transferência aprovada"}`. `to_team_id: null` libera o atleta. O histórico está em `GET /transfers`. Transferência de titular invalida a escalação padrão de origem; transferência de reserva remove-o da lista. A operação é administrativa: não autoriza nem calcula contratos, compensações, filtros geográficos, solidariedade ou orçamento.

### Árbitros

`POST /referees`:

```json
{"name":"Árbitro de teste","red":1,"yellow":3,"foul":5}
```

Os limites são cumulativos, de 0 a 12, com vermelho ≤ amarelo ≤ falta. Exemplo: 1 = vermelho, 2–3 = amarelo, 4–5 = advertência, 6–12 = jogo brusco legal. `GET /referees`, `GET /referees/{rid}`, `PATCH /referees/{rid}`. A partida recebe uma cópia dos parâmetros do árbitro ao ser criada; edições posteriores no cadastro não afetam a partida nem seu histórico. Os valores acima são apenas exemplo, não árbitro oficial.

### Escalação padrão

`PUT /teams/{tid}/default-lineup`:

```json
{"goalkeeper":"G1","outfield":["P1","P2","P3","P4","P5","P6","P7","P8","P9","P10"],"reserves":["R1","R2"]}
```

Substitua pelos IDs reais. Um goleiro, 6–10 jogadores de linha e até cinco reservas (limite técnico do protótipo). Todos devem pertencer ao elenco e não podem se repetir. O goleiro pode ser improvisado e goleiros de ofício podem jogar na linha. A posição impressa não muda. Não há formação posicional do Futebol XL.

## Partida passo a passo

### 1. Criar rascunho

`POST /matches`:

```json
{
  "home":"ID_MANDANTE", "away":"ID_VISITANTE",
  "referee_id":"ID_ARBITRO",
  "first_possession":"home", "second_half_possession":"away",
  "minutes":[0,9,18,27,36,45,54,63,72,81],
  "reserve_limit":5, "sub_limit":5,
  "competition":"Amistoso de teste"
}
```

**Os minutos são apenas exemplo técnico, não tabela oficial.** Informe a tabela correta da sua revisão. Há dez rodadas e dois tempos de cinco; o método de posse em cada tempo deve ser informado. A primeira base é 0. O intervalo mínimo de 5 minutos entre bases é uma validação técnica para comportar jogo brusco, infração, segundo amarelo, vermelho e cobrança. Se a cobrança coincidir com a base seguinte, a sequência de registro (`seq`) mantém a ordem dos eventos. Cada resposta inclui `id` e `version`; use sempre a versão mais recente.

**Posse (dev.09):** `first_possession` aceita `home`, `away` ou `random`; `second_half_possession` aceita `home`, `away` ou `opposite`. `random` é resolvido uma única vez no início efetivo da partida (probabilidade 1/2 para cada lado), não na criação do rascunho. `opposite` atribui o segundo tempo ao outro lado da posse inicial. Na interface, selecionar Sortear sugere automaticamente a opção oposta, mas o segundo tempo continua configurável manualmente. Os valores concretos são persistidos; o evento `kickoff` possui `method: "random"` quando sorteado, com o resultado em `possession`. Partidas manuais anteriores mantêm o formato histórico do evento.

### 2. Preparar as equipes

`PUT /matches/{mid}/prepare/home?version=0` (ou `away`):

```json
{"lineup":{"goalkeeper":"G1","outfield":["P1","P2","P3","P4","P5","P6"],"reserves":[]},"conditions":{"P1":{"energy":2,"injury":1,"risk":0}}}
```

Pode omitir `lineup` para manter a escalação copiada do cadastro. Condições não informadas utilizam a última condição registrada do atleta; se desconhecida, o início é bloqueado. Cada PUT substitui as condições personalizadas daquele lado. O mesmo jogador não pode atuar por dois clubes. Uma partida ativa bloqueia alterações e transferências envolvendo as equipes participantes.

### 3. Iniciar

`POST /matches/{mid}/start` com `{"version":2}` (use a versão real). A API embaralha **separadamente** os titulares de linha de cada equipe com `SystemRandom`, coloca o goleiro fora do deck e distribui três cartas. Reservas ficam fora do deck. A ordem original fica guardada para auditoria após o encerramento. Consultar ou reiniciar o servidor não reembaralha.

### 4. Jogar

`GET /matches/{mid}?side=home` ou `?side=away` mostra a mão do lado consultado, fase (`phase`), vez (`turn`), posse, placar, condições e eventos. Sem `side`, nenhuma mão é exibida. A ordem do deck não aparece na visão pública. O ambiente é local e de confiança: **não existe autenticação ou autorização por jogador**; um operador pode consultar ambos os lados. Nas partidas novas, os atletas ativos são revelados imediatamente, visitante primeiro e mandante depois. Só então visitante e mandante escolhem suas ações, ocultas até ambas serem confirmadas. A Defesa impressa e ajustada dos goleiros fica disponível em `sides[side].keeper_defense`, independentemente de `side`.

Toda decisão usa `POST /matches/{mid}/commands`, por exemplo:

```json
{"version":3,"side":"away","action":"choose_player","data":{"player":"ID_CARTA_DA_MAO"}}
```

| Fase | Comando | `data` |
|---|---|---|
| `choose_player` | `choose_player` | `{"player":"ID"}`; visitante e depois mandante, revelação imediata |
| `choose_action` | `choose_action` | `{"action":"ATK"}`; use ATK/CTRL com posse, DEF/CTRL sem posse; visitante e depois mandante |
| `choose` (legado) | `choose` | `{"player":"ID","action":"ATK"}` |
| `rough` | `rough` | `{"use":true}` ou false, após conhecer o resultado inicial |
| `shoot` | `shoot` | `{"use":true}` ou false |
| `renew` (novo fluxo) | `draw` | `{}`; compra a carta ou aplica desgaste se o deck já estiver vazio |
| `discard` | `discard` | `{"discard":"ID"}`; uma das quatro cartas da mão, inclusive a comprada |
| `renew` (legado) | `renew` | `{"discard":"ID"}` se houver deck; `{}` se vazio |
| `replace_keeper` | `replace_keeper` | `{"player":"ID_DA_MAO"}`; recomposição do gol após expulsão, sem usar reserva |
| `replace_expulsion` | `replace_expulsion` | `{"player":"ID_DESCARTE"}` |
| `reorganize_penalty`, `reorganize_goal`, `reorganize_half` | `reorganize` | `{"hand":["ID1","ID2","ID3"]}`; repetir a mão se não quiser alterar |
| `penalty` | `penalty` | `{"player":"ID_COBRADOR"}` |
| `choose_player` ou `choose` (legado), antes de qualquer escolha | `substitute` | `{"out":"ID_SAIDA","in":"ID_RESERVA"}` |

A API decide os resultados e rola d12/d8 quando necessário. Duelo normal não usa dado. O jogo segue em fases; ações fora da fase, versões desatualizadas e escolhas inelegíveis são rejeitadas. O goleiro atual pode ser selecionado para duelo e cobrança nas partidas com a regra dev.10. Nas rodadas 1–7, a mão é renovada ou sofre desgaste coletivo quando não há deck; da 8 à 10, desgaste coletivo automático. O intervalo inicia a reorganização da mão. Após gol, a reorganização ocorre depois da renovação; antes do pênalti, ocorre antes da cobrança. Pênalti sorteia uma célula do mapa do batedor e compara com a cobertura integral do goleiro; não gera desgaste. Ao final, as condições dos relacionados são gravadas no cadastro, uma única vez. O placar de mesa e o placar oficial são distintos em WO.

`GET /matches` lista os jogos; `GET /matches/{mid}/audit` retorna o registro integral somente após finalizar ou cancelar. `POST /matches/{mid}/cancel` com `{"version":N,"reason":"motivo"}` cancela e libera as equipes sem gravar a condição final dos jogadores. Não existe desfazer parcial nesta versão.

## Exportar a súmula de eventos (v0.3)

- `GET /matches/{mid}/export?format=txt`: arquivo UTF-8 legível com equipes, árbitro, competição, placares de mesa e oficial e eventos em ordem de registro, com minuto, rodada, sequência e nomes dos envolvidos.
- `GET /matches/{mid}/export?format=json`: arquivo estruturado com os mesmos metadados, identificação dos atletas e eventos completos sem substituir IDs. Inclui `complete`, `status` e `version`. Eventos de pênalti novos incluem `shot_candidates`, `selected_cell` (coordenada impressa), `shot_grid_rows`, `shot_grid_cols`, `cell` (coordenada normalizada), `keeper_coverage`, `keeper_grid_rows`, `keeper_grid_cols`, `normalized_grid_rows`, `normalized_grid_cols` e `saved`.

Ambos retornam `Content-Disposition: attachment`; abra diretamente no navegador, use Swagger ou salve via terminal. Exemplo (troque `ID_PARTIDA` pelo ID real):

```bash
curl -o sumula.txt "http://127.0.0.1:8000/matches/ID_PARTIDA/export?format=txt"
curl -o sumula.json "http://127.0.0.1:8000/matches/ID_PARTIDA/export?format=json"
```

A exportação não avança o jogo, não repete sorteios e não altera o banco. Pode ser realizada durante a partida (registro parcial), após finalização ou cancelamento. Não contém a ordem secreta do deck nem escolhas ainda não reveladas. A apresentação das cartas e o embaralhamento pré-jogo não aparecem na súmula. No fluxo novo, cada revelação do atleta ativo aparece como `active_player` no minuto-base; o resumo `player_choices` com as ações e os resultados aparece no mesmo minuto após ambas as ações serem confirmadas. No fluxo legado, apenas `player_choices` é registrado. Os demais eventos técnicos durante a partida continuam disponíveis. Não é gerada automaticamente em disco; cada chamada retorna o arquivo. Exemplos fictícios em `examples/`.

### Cronologia esportiva (v0.3)

A instrução posterior do usuário substitui a marcação do pênalti no minuto-base: agora o minuto-base é reservado à escolha dos jogadores e ações. Exemplo de lance com segundo amarelo, considerando base 0:

| Minuto | Evento |
|---:|---|
| 0 | Escolha dos jogadores (`player_choices`) |
| 1 | Jogo brusco |
| 2 | Infração / pênalti marcado |
| 3 | Segundo amarelo |
| 4 | Vermelho |
| 5 | Cobrança do pênalti e eventual gol |

Se houver somente uma sanção, a cobrança ocorre no minuto 4; se houver WO, não há cobrança. Advertência verbal continua registrada como evento disciplinar. Para lances normais, a interpretação operacional é duelo no minuto seguinte às escolhas (ou ao jogo brusco legal), finalização no seguinte e gol no minuto da finalização. Testes de Risco e manutenção de mão não consomem minutos adicionais. O início do segundo tempo recebe o sexto minuto-base e precede as escolhas daquela rodada. Não é uma tabela oficial de minutos-base; os demais valores continuam configuráveis.

## Atualização da v0.1 ou v0.2

Faça backup de `data/tiki.sqlite3` com o servidor parado. Substitua os arquivos do programa, mantendo o banco existente. Não é necessária migração de tabelas: as coordenadas individuais continuam compatíveis. Partidas históricas não são reprocessadas; eventos antigos não ganham células sorteadas retroativamente. Partidas antigas (inclusive rascunhos e partidas em andamento) mantêm os minutos e a cronologia da versão anterior; na exportação, o antigo evento `duel_reveal` é apresentado como `player_choices`, sem alterar os dados originais. Para utilizar a nova cronologia, crie uma nova partida. O campo `timeline_version` distingue as duas cronologias (1=anterior, 2=nova). As novas partidas preservam o nome das equipes ao serem criadas; para partidas antigas sem esse snapshot, o relatório usa o nome atual do cadastro. O árbitro e os jogadores mantêm os snapshots existentes.

## Regras e limites conhecidos

Base: manual experimental Card Game v0.2 (06/12/2026), decisões posteriores recuperadas no histórico de desenvolvimento sobre dez rodadas, jogo brusco, contra-ataque, desgaste coletivo e minutos de eventos. O PDF mais recente com a tabela completa não estava disponível para conferência. Esta implementação é uma base de teste, não uma nova consolidação.

- Jogo brusco pela equipe inicialmente perdedora, independentemente da posse; desde v0.7, empate abre jogo brusco para o defensor e mantém a posse original se o resultado final continuar empatado (partidas anteriores preservam a regra antiga). Bônus do d12 vale só no duelo; finalização usa resultado original. Contra-ataque interpretado operacionalmente como vitória de CTRL sem posse contra ATK; confirmar com a revisão final.
- Ordem física provisória: calcular atributos antes do desgaste; testar Risco já ativo antes da energia normal, mas energia adicional do jogo brusco pode ativar o teste no mesmo lance. Resistência adiciona lesão sem recalcular resultados anteriores.
- Advertência verbal registrada como sanção no minuto seguinte. WO preserva placar se a diferença contra o infrator já for de pelo menos três gols (desempate de gravidade pendente).
- Pênalti sem grid conhecido do goleiro ou cobrador bloqueia a cobrança; não há cobertura fictícia. Goleiro improvisado tem -10 DEF na finalização normal. Desde dev.10, o goleiro pode atuar no duelo e ser expulso; veja a recomposição do gol na seção do Commit 10.
- Sem forma na fórmula, sem estatísticas sazonais automáticas de Forma/Uso, sem suspensões futuras automáticas. Cartões da partida e eventos ficam registrados para integração posterior.
- Limites de reservas/substituições informados por jogo, com teto técnico de 5. Sem motor de economia, inscrições, calendário, contratos ou competições; sem IA adversária, interface visual de campo ou multiplayer autenticado. Sem importação automática de elencos antigos.
- Uma partida só pode ser iniciada se as duas escalações e condições forem válidas. O cadastro não pode ser alterado durante uma partida ativa das equipes. Nenhuma alteração modifica jogos encerrados.

## Testes

Execute `python -m unittest discover -s tests -v`. Os testes usam banco temporário, dados fictícios e cobrem partida completa, persistência, escalação temporária, ocultação de deck/mão, versões concorrentes, transferências, pênalti, expulsão/WO e cadastro de árbitros com snapshot dos limites. Também verificam a escolha no minuto-base, a cronologia do segundo amarelo, a ocultação de escolhas pendentes, a compatibilidade da súmula antiga, sorteio de múltiplos alvos, gol e defesa, conversão de grid, rejeição de células inválidas, exportação TXT/JSON e preservação de nomes históricos. Não constituem homologação integral do regulamento.

## Interface web local — edição 0.2 (motor API 0.4.0)

A versão com interface inclui todo o backend v0.4 e os arquivos estáticos `web/index.html`, `web/style.css` e `web/app.js`. Nenhuma dependência de frontend, CDN ou servidor Node é necessária. O navegador usa somente os endpoints da API global. O esquema SQLite permanece compatível. A vista pública inclui o indicador booleano `substitutions_open`, para mostrar o botão de troca quando o motor permite substituições.

### Instalação e abertura

1. Extraia o ZIP em uma pasta. Se estiver atualizando, **faça backup do banco anterior** e copie `data/tiki.sqlite3` para a nova pasta, ou aponte a variável `TIKI_DB` para o banco que já utiliza. Não copie bases de teste.
2. No terminal, dentro da pasta `tiki_taktiks_api`, execute `python -m pip install -r requirements.txt`.
3. Execute `python main.py` (Windows: também pode usar `iniciar.bat`; Linux: `./iniciar.sh`, após instalar as dependências). Deixe o terminal aberto.
4. No navegador acesse `http://127.0.0.1:8000/`. O Swagger continua em `/docs`, a interface também em `/ui` e os metadados da API antes servidos em `/` passam a `/api-info`.

### Uso

- Equipes: cadastrar, editar, abrir elenco e definir a escalação padrão.
- Jogadores: filtrar por nome/equipe, cadastrar atributos e condições; mapas de pênalti editáveis clicando nas células (4 ou 6 linhas), inclusive cobertura vazia conhecida. Campos desconhecidos não são convertidos automaticamente em zero. Transferir pelo botão próprio, com histórico.
- Árbitros: registrar e editar os limites cumulativos.
- Nova partida: definir equipes, árbitro, competição, posse dos dois tempos, limites e minutos-base. A sugestão de minutos 0,9,18,27,36,45,54,63,72,81 e os limites iniciais 5 são preenchimentos editáveis, não nova regra aprovada.
- Preparação: editar as escalações temporárias e condições de cada relacionado. Confirmar o início; a API embaralha os decks.
- Mesa: conferir placar, rodada, posse e zonas. Passar o controle ao jogador indicado, revelar sua mão, selecionar e revelar o atleta, depois selecionar a ação quando ambos os atletas estiverem revelados. Na renovação, comprar antes de escolher o descarte. A Defesa ajustada dos goleiros permanece visível na mesa. Cada fase mostra os controles correspondentes: jogo brusco, chute, renovação, reorganização, pênalti, recomposição ou substituição. O adversário não recebe a mão na consulta normal de turno. A interface permite acesso ao mandante antes da primeira escolha de atleta para substituições. A proteção é apenas de passagem de controle, não autenticação: não usar com adversários não confiáveis ou expor o servidor à rede.
- Histórico: reabrir partidas interrompidas, ver resultados e exportar TXT/JSON. O painel de eventos mostra os últimos primeiro; a exportação segue a ordem de registro.

### Escopo e validação

A interface é para dois participantes locais no mesmo dispositivo, sem IA, autenticação, jogo online ou gestão financeira completa. Cartas são representações textuais dos dados cadastrados, sem imagens Adrenalyn. Não se incluem elencos de demonstração na base de produção. As pendências anteriores do motor continuam vigentes, exceto a correção do tamanho do grid. A interface não permite editar lances já resolvidos; o histórico permanece auditável. Validação histórica da interface 0.1: 11 testes originais do backend e fluxo de navegador Chromium com ponte de testes HTTP para a API real (cadastro de equipe/árbitro, preparação, 10 rodadas, 74 ações, resultado e endpoint TXT). A navegação HTTP direta do Chromium estava bloqueada pela política do ambiente de testes; os endpoints foram exercitados via ponte e o servidor HTTP foi verificado separadamente. Não é um teste de instalação no computador do usuário.


## Atualização v0.4 — grid 4×6 e exportação administrativa

**REGRA EM TESTE — correção expressa do usuário:** o padrão atual é 4 linhas e 6 colunas (24 células), não 4×8. A alteração substitui apenas a dimensão de referência do pênalti na variante Card Game. O sorteio uniforme das células impressas do batedor, a defesa por cobertura e a cronologia permanecem inalterados. Afeta o editor de jogadores, a validação de dados, o motor de pênaltis e a identificação dos grids na súmula.

- `grid_rows` e `grid_cols` identificam o tamanho do mapa de origem. Novos cadastros sem dimensão explícita são 4×6; `grid_rows:6` sem colunas indica 6×8. Formatos aceitos: 4×6, 4×8 legado, 6×8 antigo. Cadastros persistidos anteriormente, sem `grid_cols`, são interpretados como oito colunas. Editar um nome ou atributos não altera mapas antigos. Ao trocar o formato no editor, é necessário confirmar a limpeza dos mapas no formulário e remarcar as células da carta física antes de salvar. Nenhuma conversão destrutiva em massa é feita.
- **Interpretação provisória para compatibilidade (não aprovada):** em partidas novas, cartas antigas de oito colunas são normalizadas para seis, de forma simétrica: 1→1, 2–3→2, 4→3, 5→4, 6–7→5, 8→6. A regra anterior das linhas permanece: 1–2→1, 3→2, 4→3, 5–6→4. O sorteio ocorre antes da conversão e a cobertura do goleiro é a união das células convertidas. A correspondência entre coleções exige validação do usuário; para cartas 4×6 não há conversão. Dados históricos e partidas já iniciadas antes desta versão conservam a referência 4×8. Rascunhos ainda não iniciados usarão 4×6 ao começar; a cronologia que já possuíam é preservada.

### Exportar dados pelo menu da interface

Na barra lateral, abra **Exportar dados**. É possível obter:

- **SQLite:** `GET /data/export?format=sqlite` — cópia integral consistente do banco, incluindo estados das partidas, IDs, escalações, árbitros, condições, transferências e histórico. Usa a operação de backup do SQLite, não a cópia de um arquivo aberto. Não precisa parar o servidor para exportar. Para restaurar, utilize o importador da v0.5 descrito abaixo.
- **JSON completo:** `GET /data/export?format=json` — arquivo estruturado, com versão, data UTC e grupos `teams`, `players`, `referees`, `transfers`, `matches`. A leitura é feita em uma transação consistente. JSON também pode ser restaurado pelo importador da v0.5.
- **JSON por categoria:** `GET /data/export?format=json&scope=players` (também `teams`, `referees`, `transfers`, `matches`). IDs são mantidos para cruzar os dados. Cada arquivo é uma fotografia independente no instante da exportação.
- **Súmulas TXT e JSON** continuam disponíveis no histórico, separadas dos backups administrativos.

**Privacidade de jogo:** exportações completas e de partidas são administrativas e incluem mãos, decks e escolhas ocultas. Não as compartilhe com o adversário enquanto joga. A API local continua sem autenticação; não a exponha à rede pública. Nenhum arquivo é enviado a um serviço externo.

**Validação v0.4:** 15 testes automatizados de backend, incluindo novos e antigos grids, defesa entre coleções, conversão, exportação por categoria, integridade do SQLite e restauração de partida em andamento. Exemplos anteriores de súmulas podem manter o formato histórico. Não há mudança econômica, contratual ou nos demais mecanismos do motor.

Teste de interface v0.2: Chromium com ponte para TestClient (HTTP direto bloqueado neste ambiente), verificando 24 células no padrão, troca para 48 células no formato antigo, retorno a 24, persistência da coordenada 4:6 e links das cinco categorias de exportação. Os downloads e a restauração foram verificados no backend. Não é uma instalação testada no computador do usuário.

## Interface v0.3 / API v0.4.1 — OVR acima de 300

Decisão expressa do usuário: o OVR pode superar 300, embora raramente. A validação do cadastro e da edição aceita qualquer inteiro não negativo ou `null` (desconhecido); o formulário web não tem teto de 300. Não se calcula nem se limita o OVR pela soma dos atributos. Os registros, snapshots e exportações preservam o valor informado. Nenhuma migração SQLite é necessária.

A decisão substitui o limite 0–300 da gestão experimental 1872.2; quando esse motor for integrado, salários, compensações, M16 e solidariedade deverão utilizar o OVR integral, sem teto artificial. Esta versão não implementa nem altera as fórmulas de gestão ou as regras de partida. Os documentos consolidados externos não foram editados.

## Interface v0.4 / API v0.5.0 — Importação de dados

Acesse **Importar / exportar** no menu lateral. Selecione um arquivo administrativo JSON (completo ou por categoria) ou um backup SQLite produzido pelo Card Game (até 100 MiB). Escolha o modo e clique em **Validar arquivo e revisar**. A prévia é transacional e não altera o banco.

- **Restaurar campanha completa:** exige arquivo completo e confirmação explícita; substitui todos os registros do banco, inclusive partidas em andamento. Preserva IDs, versões, baralho, mão, escolhas pendentes, atributos e histórico.
- **Adicionar registros:** aceita arquivo completo ou parcial, insere IDs novos e ignora IDs com dados idênticos. Divergências no mesmo ID ou referências ausentes cancelam toda a operação; não sobrescreve nem remapeia IDs. Uma exportação de categoria pode depender de outras categorias já presentes (por exemplo, jogadores precisam de seus clubes; equipes com escalação precisam dos jogadores). Para migrar para um banco vazio, prefira a exportação completa.
- Antes de cada importação que altera o banco, salva uma cópia do estado anterior em `data/backups/` (ou na pasta `backups` junto ao banco configurado em `TIKI_DB`). O botão exibido após a operação permite baixar essa cópia; ela pode ser restaurada pelo mesmo importador.
- São validados o esquema, os cadastros, as referências, as zonas e os dados básicos das partidas. Não executa SQL arbitrário do arquivo enviado. Não é um conversor de bancos de outros jogos, planilhas ou súmulas. Importação de arquivos administrativos confiáveis; não exponha o servidor à internet. Feche outras abas de jogo durante a restauração para evitar comandos de uma sessão desatualizada.
- Não reprocessa partidas, sorteios, transferências ou efeitos físicos. Não modifica regras esportivas. Mapas legados sem `grid_cols` são interpretados como 8 colunas, como nas versões anteriores.

### API

`POST /data/import?mode=replace&preview=true` recebe o arquivo como corpo bruto (`application/octet-stream`). Use `mode=merge` para adicionar sem substituir. `preview=true` é o padrão. A efetivação exige `preview=false`; para substituição, também `confirm=true`. O arquivo é validado novamente ao confirmar. O resultado contém contagens e, quando houve alteração, o nome do backup automático.

```bash
curl -X POST 'http://127.0.0.1:8000/data/import?mode=replace&preview=true' -H 'Content-Type: application/octet-stream' --data-binary @campanha.json
curl -X POST 'http://127.0.0.1:8000/data/import?mode=replace&preview=false&confirm=true' -H 'Content-Type: application/octet-stream' --data-binary @campanha.json
```

`GET /data/backups/{name}` baixa a cópia automática indicada no resultado da importação. A exportação existente permanece inalterada (versão administrativa do esquema 1).

**Testes:** `python -m unittest discover -s tests -v` — 20 testes aprovados, incluindo restauração JSON/SQLite, retomada de partida, backup automático, importação parcial idempotente, conflitos e rollback, referências inválidas, histórico de transferência e súmula.

**Interface:** fluxo de seleção do arquivo, prévia, confirmação e restauração verificado no Chromium com ponte para a API real (acesso HTTP direto bloqueado no ambiente de testes).


## Interface v0.5 / API v0.5.1 — Goleiro de ofício na linha

**REGRA EM TESTE — alteração solicitada pelo usuário.** A escalação padrão, a preparação específica de uma partida e a substituição aceitam goleiros de ofício como jogadores de linha. A posição impressa permanece GOL; não é necessário editar a carta.

Interpretação operacional da penalidade de 10 pontos: na linha, um goleiro de ofício tem −10 em qualquer ação de DEF, CTRL ou ATK, além de −2×Energia e −5×Lesão. Uma finalização normal usa o resultado original do duelo, já reduzido: não se aplica −10 novamente. No gol, um goleiro de ofício não recebe redutor posicional; o jogador de linha improvisado no gol continua com −10 DEF nas finalizações normais. Não se modifica OVR, atributos impressos, desgaste ou mapas de pênaltis. Um goleiro na linha pode cobrar pênalti se possuir mapa de cobrança conhecido, seguindo o sorteio normal.

A interface indica a improvisação nas cartas e mostra os resultados ajustados. A súmula JSON registra `position_penalties` na escolha dos jogadores e nas finalizações novas; a súmula TXT identifica o redutor na escolha. Não há mudança de esquema SQLite; eventos antigos não são recalculados. Em partidas já iniciadas, a nova possibilidade vale para substituições e lances futuros.

## Interface v0.6 / API v0.6.0 — Sequência de jogo e Defesa visível

**REGRA EM TESTE — decisões expressas:** substitui a ordem antiga descarte → compra por compra → descarte e substitui a seleção conjunta de atleta/ação por duas etapas (visitante → mandante em cada etapa). O atleta escolhido é público imediatamente; manter a ação oculta até as duas confirmações é uma interpretação operacional, não uma nova regra aprovada.

- Ao comprar, a mão passa de três para quatro cartas; o descarte pode ser de qualquer uma delas, inclusive a recém-comprada. Se o deck estiver vazio antes da compra, aplica-se o desgaste coletivo previsto. Não há desgaste coletivo extra apenas porque a compra esvaziou o deck. As rodadas 8–10 continuam com desgaste automático.
- A mesa mostra os atletas ativos e as DEF impressas e ajustadas de ambos os goleiros, inclusive durante a passagem de controle. DEF ajustada = DEF impressa − 2 × Energia − 5 × Lesão − 10 quando o goleiro é improvisado. O cálculo continua no motor. Não modifica atributos impressos, pênaltis ou OVR.
- As escolhas de atleta são registradas no minuto-base e as ações são resumidas no mesmo minuto; os eventos subsequentes conservam a cronologia anterior. A compra não expõe o ID da carta adquirida ao adversário.
- `flow_version=2` identifica o novo fluxo. Partidas já iniciadas sem este campo (ou com valor 1) conservam o fluxo legado; rascunhos ainda não iniciados passam ao fluxo novo na inicialização. Não há migração de tabelas, reembaralhamento nem alteração de súmulas históricas. Importação JSON/SQLite admite as novas fases, incluindo mão de quatro cartas à espera do descarte.

## Interface v0.7 / API v0.7.0 — Fichas e empates

**REGRA EM TESTE — substitui o desempate em favor do defensor.** Em um duelo empatado inicialmente, o defensor recebe a opção de jogo brusco. Se recusar, a posse permanece com a equipe que iniciou o lance com a bola. Se usar jogo brusco, as regras já existentes de d12, Resistência, infração e disciplina são aplicadas. Se o resultado final do duelo continuar empatado (inclusive após um bote legal), a posse inicial é mantida. Interpretação operacional: empate não é vitória, portanto não habilita finalização. O empate de finalização contra a Defesa do goleiro continua sendo defesa, sem alteração.

Partidas novas usam `duel_rules_version=2`; partidas antigas sem esse campo usam a regra anterior (`1`), inclusive se importadas ou retomadas. Rascunhos antigos sem esse campo usam a regra nova ao iniciar. Eventos empatados registram `winner: null`, `tied: true` e `possession` na súmula JSON; TXT e mesa identificam explicitamente o empate e a posse mantida.

Fichas gráficas de Energia (amarelo/raio), Risco (laranja/exclamação) e Lesão (vermelho/cruz) aparecem nas cartas e nos goleiros da mesa. Cada categoria exibe até três fichas sobrepostas e o total numérico exato (inclusive quando superior a três); zero é uma ficha vazada. Não altera os valores do motor.

**Validação v0.7:** 31 testes automatizados aprovados, incluindo empate, jogo brusco legal e ilegal, empate após bote e restauração do estado pendente. Interface conferida no Chromium usando ponte para a API real (HTTP direto bloqueado pelo ambiente).

## Interface v0.8 / API v0.8.0 — Visualização de mapas de pênalti

- Durante `reorganize_penalty`, o atacante vê os mapas de cobrança de todas as cartas elegíveis (mão e descartes); durante `penalty`, vê os mapas dos três jogadores da mão.
- O mapa de defesa do goleiro adversário permanece visível durante as duas fases, inclusive na passagem de controle. A defesa ajustada continua na mesa.
- O novo campo de consulta `penalty_preview` contém a cobertura do goleiro e os mapas dos candidatos apenas na visão privada do atacante em sua vez. Não registra eventos, não sorteia células e não altera o estado persistido.
- Os mapas são exibidos no formato usado pela partida (4 × 6 para jogos novos; 4 × 8 em jogos legados), com indicação do formato original quando convertido. Se duas células originais convergirem para uma célula normalizada, o número nessa célula indica a multiplicidade de possibilidades; o sorteio permanece entre as células originais.
- Mapa desconhecido é identificado explicitamente, sem confundir com cobertura conhecida vazia. Mapas incompatíveis são sinalizados. Nenhuma regra esportiva, dado de cadastro ou schema SQLite foi alterado.

**Validação v0.8:** 33 testes automatizados aprovados. Fluxo visual conferido no Chromium usando uma ponte de testes com a API real (o acesso HTTP direto é bloqueado pelo ambiente de teste). Foram verificadas a reorganização de ambas as equipes, a seleção de três cartas incluindo um descarte, a escolha final do batedor, a cobrança e o desaparecimento dos mapas após o lance.


## v0.9.0-dev.01 — Commit 01: exclusão definitiva de jogadores

`feat/editor-delete-player` — alteração administrativa, sem mudança nas regras de partida.

Na tela **Jogadores** (inclusive ao abrir **Equipes → Elenco** ou filtrar agentes livres), use **Excluir**, marque a confirmação e clique em **Excluir definitivamente**. A ação remove a linha da tabela `players`, incluindo atributos, condição física e mapas. Não é uma transferência, não cria agente livre e não é reversível pela interface. Para liberar um atleta sem apagar seu cadastro, continue usando **Transferir → Agente livre**.

- Endpoint `DELETE /players/{pid}`: retorna `200` com `id`, `deleted`, `default_lineup_affected`, `default_lineup_invalidated` e `updated_drafts`. ID inexistente retorna `404`; bloqueio de partida ativa retorna `409` e não altera dados. A API mantém o bloqueio administrativo de toda equipe em partida ativa, mesmo para jogadores não relacionados. Também verifica diretamente os snapshots de partidas em andamento.
- Escalação padrão e preparações em rascunho: remove o jogador se a escalação continuar válida (um goleiro e ao menos seis jogadores de linha); caso contrário, limpa a escalação afetada, exigindo nova seleção. Remove as condições personalizadas correspondentes; ao limpar a escalação de rascunho, limpa também suas condições. Rascunhos afetados recebem nova versão para impedir edição concorrente com dados desatualizados.
- Partidas encerradas e canceladas permanecem intactas, com snapshots de atletas e súmulas preservados. Exportações de cadastro não incluem o jogador excluído; exportações históricas mantêm referências anteriores. O histórico de transferências preserva seus registros, acrescentando `player_deleted: true` e `player_name` (nome do cadastro no momento da exclusão). Não se trata de um cadastro residual. Não são criadas transferências artificiais.
- O esquema SQLite migra automaticamente e de forma transacional a tabela `transfers`: a coluna histórica `player_id` deixa de exigir a existência do cadastro atual. As demais chaves estrangeiras permanecem. A importação verifica a existência dos jogadores de partidas ativas e de transferências sem marcação de exclusão; snapshots encerrados/cancelados são independentes do cadastro atual. O formato administrativo continua `schema_version: 1`; os arquivos anteriores podem ser importados nesta versão. A v0.8 não foi projetada para importar arquivos novos contendo referências históricas a jogadores excluídos.

**Atualização:** antes de iniciar esta versão, exporte um backup completo SQLite na v0.8 e guarde-o fora da pasta do programa. Encerre o servidor antigo, extraia o ZIP em nova pasta e copie o banco anterior para `data/tiki.sqlite3`. O servidor fará a migração no primeiro início. Para voltar à v0.8, use o backup anterior à migração (alterações posteriores não serão recuperadas nesse retorno).

**Validação desta entrega:** 40 testes automatizados (33 anteriores + 7 novos), incluindo exclusão de agentes livres, escalações e rascunhos, exclusão do goleiro, bloqueio e atomicidade em partida ativa, preservação de canceladas/encerradas e transferências, restauração JSON/SQLite, migração de banco legado e rejeição de transferências órfãs sem marcação. JavaScript validado com `node --check web/app.js`. Fluxo de confirmação, cancelamento e exclusão pela interface conferido no Chromium com ponte para a API real; HTTP direto bloqueado pelo ambiente de testes. Nenhuma funcionalidade dos commits 02–12 foi implementada nesta entrega.


## v0.9.0-dev.02 — Commit 02: exclusão de partidas do histórico

`feat/history-delete-match` — alteração exclusivamente administrativa.

Em **Partidas e histórico**, o botão **Excluir** aparece ao lado de **Abrir** apenas em partidas encerradas ou canceladas. O diálogo identifica o confronto, placar e estado. Marque a confirmação e pressione **Excluir definitivamente**; cancelar ou fechar o diálogo não modifica o banco. Para remover um rascunho ou uma partida em andamento, abra-a e use **Cancelar partida** antes de excluir.

- `DELETE /matches/{mid}?version=N` retorna `200` com `id`, `deleted: true` e `previous_status`. Use a versão retornada por `GET /matches`. Partida inexistente: `404`; versão desatualizada ou estado não permitido: `409`; versão ausente ou inválida: `422`. Verificação e exclusão ocorrem na mesma transação de escrita.
- Remove definitivamente a linha de `matches`, incluindo eventos, súmula, snapshots e auditoria. Não há desfazer pela interface. Equipes, jogadores, árbitros, escalações, transferências e demais partidas permanecem inalterados. As condições físicas já gravadas ao encerrar a partida não são revertidas.
- Exportações administrativas posteriores não incluem a partida excluída; os endpoints da súmula e auditoria passam a retornar `404`. Arquivos previamente exportados não são alterados e podem restaurar a partida via importação administrativa, sujeita às validações existentes. Faça backup antes de excluir dados importantes.
- Sem mudança no esquema SQLite, nas regras ou no motor de partidas. Compatível com o banco dev.01. Nenhum dos commits 03–12 foi antecipado.

**Validação desta entrega:** 44 testes automatizados aprovados (40 anteriores + 4 novos), incluindo exclusão de partida encerrada, preservação dos demais dados e condições físicas, cancelamento obrigatório, controle de versão, ausência de registros em exportações novas e recuperação por backups anteriores. JavaScript validado com `node --check web/app.js`. Teste de interface no Chromium validou o filtro, a disponibilidade do botão por estado, confirmação obrigatória, cancelamento do diálogo, exclusão e atualização da lista; a comunicação foi feita por ponte para a API real porque o ambiente bloqueia navegação HTTP direta.


## v0.9.0-dev.03 — Commit 03: ordenação por posição

- `GET /players` (inclusive com filtros) e `GET /teams/{id}` (`roster`) exibem os jogadores na ordem GOL → DEF → MEI → ATA, usando a posição original cadastrada.
- Dentro de cada posição, nomes são ordenados alfabeticamente, desconsiderando caixa e acentos na chave principal, com desempate determinístico por nome e ID.
- A listagem geral, elencos, agentes livres, editor de escalação padrão e editor de preparação usam a mesma ordem; o resumo da preparação ordena linha e reservas separadamente. O goleiro escalado continua em seu campo próprio.
- Não altera atributos, funções, condições físicas, ordem de escalações salvas, decks, exportações históricas ou regras. Ao editar uma escalação, os atletas que permanecem na mesma função mantêm sua ordem interna; novos atletas entram ao final do grupo.
- Sem migração adicional do banco. Não inclui os atributos adicionais ou listas dinâmicas previstos nos commits seguintes.

**Validação desta entrega:** 47 testes automatizados aprovados (44 anteriores + 3 novos). Os novos testes cobrem listagens e filtros, edição de posição, transferência e preservação do estado de partidas e escalações. JavaScript validado com `node --check web/app.js`. No Chromium, usando uma ponte para a API real (navegação HTTP direta bloqueada no ambiente), foram verificados elenco, busca, escalação padrão, resumo da preparação e editor de preparação, inclusive salvamento sem reordenar a escalação persistida.


## v0.9.0-dev.04 — Commit 04: atributos na escalação

- O editor de escalação padrão mostra posição original e os valores impressos DEF, CTRL, ATK e OVR em colunas separadas, inclusive para atletas não relacionados. OVR ausente aparece como `—`; zero e valores acima de 300 são exibidos integralmente.
- No editor de preparação e no resumo das duas equipes, os atributos impressos permanecem visíveis e os ajustados aparecem abaixo, em verde. As condições específicas da partida prevalecem sobre o cadastro. O resumo apresenta também Energia/Lesão/Risco (E/L/R).
- A prévia responde imediatamente à mudança de função e condição física (inclusive preenchimento de desconhecidos com zero), usando os redutores vigentes: `atributo - 2*energia - 5*lesão - penalidade_posicional`. Goleiro de ofício na linha: −10 nos três atributos; atleta de linha no gol: −10 DEF. Para a função de goleiro, apenas DEF ajustada é aplicável. Para reservas e não relacionados, a prévia usa somente o redutor físico, pois a função em campo ainda não foi definida. Risco não reduz os atributos diretamente.
- Condições desconhecidas, incompletas ou inválidas (inclusive incompatibilidade entre Energia e Risco) não geram estimativas ajustadas. Ao limpar todos os campos, usa-se a condição cadastrada quando conhecida, conforme o comportamento de salvamento existente. OVR nunca sofre redutores.
- Não altera a composição, ordem, regras, validações da API, esquema SQLite nem estados das partidas. O cálculo na interface é apenas uma prévia visual; a resolução continua no motor de partidas. Alterações de condições na preparação não modificam o cadastro. A escalação dinâmica em três listas fica para o Commit 05; a horizontalização geral fica para o Commit 08.

**Validação:** 47 testes de regressão da API e um novo teste automatizado de interface no Chromium (48 testes aprovados neste ambiente). O teste de interface usa a API real via TestClient, compara a prévia à função de cálculo do motor e verifica valores impressos, OVR ausente/zero/acima de 300, improvisação, Risco, condições inválidas/desconhecidas, persistência e preservação da ordem interna e do cadastro. Sintaxe JavaScript validada com `node --check web/app.js`. Para repetir o teste de interface, instale opcionalmente `playwright` e Chromium e execute `python -m pytest -q tests/test_lineup_ui.py` (se necessário, defina `TIKI_CHROMIUM` para o executável). Sem essas dependências, o teste de interface é ignorado; o restante da suíte não depende delas.


## v0.9.0-dev.05 — Commit 05: escalação dinâmica

- O editor de escalação padrão e o editor de preparação da partida possuem três listas: **Titulares**, **Reservas** e **Não relacionados**. Cada atleta aparece uma única vez, na lista correspondente à função selecionada. Dentro de cada lista a ordem segue a posição impressa GOL → DEF → MEI → ATA e o nome.
- O dropdown permite escolher Goleiro, Titular de linha, Reserva ou Não relacionado. Mover o atleta atualiza imediatamente a lista, os contadores e a prévia de atributos, sem perder os valores físicos digitados.
- Opcionalmente, arraste pela alça ⠿ à esquerda do nome até o cabeçalho da lista de destino (inclusive listas vazias). Arrastar para Titulares atribui a função de linha, exceto quando o jogador já está nessa lista, caso em que não altera a função. A escolha de goleiro é explícita pelo dropdown; não há troca automática de goleiro. O dropdown permanece como alternativa para teclado e dispositivos sem arrastar e soltar.
- O contador informa quantidades e inconsistências: exatamente um goleiro, de seis a dez titulares de linha e o limite de reservas (cinco na escalação padrão ou o limite definido para a partida). Estados temporariamente inválidos são permitidos durante a edição, mas não podem ser salvos. A API continua validando a escalação.
- Salvar conserva a ordem interna anterior dos atletas que mantiveram a função. Cancelar descarta as alterações locais. A preparação não altera a escalação padrão ou as condições físicas do cadastro.
- Preserva os atributos impressos e ajustados do Commit 04. Não altera regras, motor de partidas, esquema SQLite, formato de importação/exportação ou súmulas. As três listas são dispostas verticalmente para manter os atributos e os campos E/L/R legíveis. A horizontalização da mesa será tratada separadamente no Commit 08.

**Validação:** testes de interface Chromium via TestClient (API real) cobrem dropdown, movimentação por arrastar, listas vazias, contadores, troca explícita de goleiro, limites, cancelamento, persistência e condições físicas. O teste anterior de atributos passa a verificar a ordenação dentro de cada grupo, em vez da tabela única. Sintaxe JavaScript verificada com `node --check web/app.js`.

Suíte completa: 49 testes aprovados (47 de API e 2 de interface). A execução completa registrou um aviso de encerramento do Playwright depois das asserções; os dois testes de interface foram repetidos após aguardar o término das operações assíncronas e passaram sem esse aviso.


## v0.9.0-dev.06 — Commit 06: escalação na súmula

- A súmula TXT contém a seção `ESCALAÇÕES INICIAIS` antes dos eventos, separando mandante e visitante, goleiro escalado, titulares de linha e reservas; indica posição original e quantidade de relacionados. A súmula JSON inclui `lineups.home` e `lineups.away`, cada um com `goalkeeper` (objeto), `outfield` e `reserves` (listas). Cada atleta tem `id`, `name` e `position`.
- A API de visualização da partida expõe a mesma informação em `initial_lineups`. Na súmula web, a seção é recolhível, inicialmente fechada durante a partida e aberta após o encerramento ou cancelamento de uma partida iniciada.
- Utiliza exclusivamente as escalações efetivas e o snapshot de atletas armazenados no início da partida (`lineups` e `initial_players`), nunca a escalação padrão atual nem as zonas de jogo. Preserva o goleiro inicial mesmo que substituído, o banco original e os nomes/posições históricos. Atletas não relacionados não são listados; não expõe mãos, ordem do deck ou escolhas pendentes.
- Em rascunhos ou cancelamentos antes do início, `lineups` é `null`: não houve escalação efetiva. Partidas antigas com snapshots existentes passam a mostrar a nova seção ao consultar/exportar; não se reescrevem eventos ou registros nem arquivos já baixados. Não há migração de banco, mudança no motor ou alteração de regra esportiva.
- Exemplos TXT/JSON gerados pelo motor nesta versão em `examples/` (dados fictícios). Validação: 52 testes da suíte (49 anteriores + 3 de backend) aprovados, mais 1 novo teste Chromium aprovado separadamente, total de 53 testes. O teste web usa ponte com TestClient e a API real.


## v0.9.0-dev.07 — Commit 07: menu lateral recolhível

- O botão **Ocultar menu** no cabeçalho recolhe completamente a barra lateral e libera sua coluna para o conteúdo. **Mostrar menu** restaura a barra. Disponível em todas as páginas, inclusive partidas; funciona por teclado e em telas estreitas.
- A preferência é gravada no `localStorage` da origem do navegador; o padrão é menu aberto. Se o armazenamento estiver bloqueado, a alternância ainda funciona na sessão atual. A preferência não integra os backups da campanha.
- Alternar o menu não atualiza a página, não envia requisições à API e não altera a seleção de cartas, os eventos, o estado privado ou as condições da partida.
- Sem migração ou mudança de regra. A horizontalização interna da mesa é reservada ao Commit 08.
- Teste opcional: `python -m pytest tests/test_sidebar_ui.py -q` com Playwright e Chromium. No ambiente de desenvolvimento, a navegação HTTP é bloqueada: o teste usa ponte para a API real e simulação síncrona do armazenamento local para verificar gravação e restauração da preferência.


## v0.9.0-dev.08 — Commit 08: horizontalização da mesa

- A mesa em andamento ocupa toda a largura disponível. As duas equipes ficam lado a lado, cada uma com os contadores de deck, descarte e mão, goleiro (DEF impressa e ajustada) e jogador ativo. Placar e minutos-base no topo; mão, ações e substituição abaixo; súmula em coluna independente à direita. O menu recolhível do Commit 07 continua disponível.
- A súmula possui rolagem própria no modo desktop (viewport a partir de 1100 × 700); as escalações iniciais ficam dentro dessa área. O estado da expansão é preservado durante escolhas locais. A mesa permite rolagem normal quando necessário em telas menores, zoom elevado ou conteúdo excepcionalmente longo, evitando cortar comandos.
- A mão e a pilha de descarte durante reorganizações são paginadas em grupos de quatro cartas; as escolhas permanecem selecionadas ao navegar entre páginas. A passagem de controle continua ocultando as mãos. Os mapas de pênalti ficam junto da mão, com a cobertura do goleiro adversário disponível. A consulta de reservas e goleiro abre uma janela de leitura, preservando a seleção.
- Não há migração de banco, mudanças de regras, eventos exportados ou estados esportivos. Apenas interface, documentação e versão informativa da API/exportação foram alteradas.
- Validação: 55 testes aprovados em quatro execuções separadas (50 backend, 3 de escalação/súmula, 1 do menu e 1 novo de layout). O novo teste utiliza Chromium com ponte para a API real (TestClient); verifica viewports de 1366 × 768 e 1920 × 1080, paginação e mapas de pênalti, menu aberto/recolhido, consulta de reservas, seleção persistente e fallback para 390 px. Para repetir: `python -m unittest discover -s tests -p test_widescreen_ui.py` (Playwright e Chromium opcionais).


## v0.9.0-dev.09 — Commit 09: sorteio da posse inicial

**REGRA EM TESTE — complementa a escolha manual de posse.**

- Opção Sortear na configuração da partida, com 50% de chance para cada equipe. O sorteio usa `SystemRandom.choice`, após as validações iniciais e dentro da transação de início.
- Posse no segundo tempo: escolha manual ou oposta à inicial. A UI sugere a opção oposta quando se escolhe Sortear; o usuário pode alterá-la. Não altera a prioridade de seleção de atleta/ação do visitante.
- Rascunhos registram apenas a configuração; iniciar resolve a posse e grava o resultado. A súmula web, TXT e JSON identifica o sorteio no evento de início (0'). A abertura, exportação e importação de uma partida iniciada não sorteiam novamente.
- Importação JSON/SQLite aceita rascunhos com opções ainda pendentes e exige valores concretos em partidas iniciadas. Nenhuma migração do esquema SQLite. Backups com novas opções de rascunho requerem dev.09 ou posterior para importação.
- O motor só mudou na inicialização; as demais regras e o layout horizontal da mesa permanecem como na dev.08.
- Validação: 60 testes aprovados em cinco execuções separadas (54 API e 6 de interface). Quatro novos na API (ambos os resultados, intervalo, escolhas manuais, falha de início, persistência e importação) e um novo teste Chromium via ponte com a API real (`python -m unittest discover -s tests -p test_kickoff_ui.py`).

## v0.9.0-dev.10 — Commit 10: participação ativa do goleiro

**REGRA EM TESTE — complementa a seleção de jogadores ativos e cobradores.** O goleiro atual (de ofício ou improvisado) pode ser selecionado além das três cartas da mão. A interface identifica a quarta opção como `Goleiro · fora da mão`. O goleiro não muda de zona, continua defendendo e não participa da compra, descarte ou reorganização da mão. A seleção e a ação seguem a ordem vigente: visitante primeiro, mandante depois.

Interpretações operacionais para aprovação no playtest:

- Quando atua no duelo, o atleta exerce uma função de linha: `atributo - 2*energia - 5*lesão - 10` se GOL de ofício; sem redutor posicional se originalmente de linha. Quando defende uma finalização, usa a função de goleiro, com as penalidades anteriores. O goleiro pode finalizar como qualquer outro ativo. Não fica uma meta vazia.
- O desgaste e os testes de risco do duelo são os mesmos dos outros ativos. Se o goleiro também defender uma finalização no mesmo lance, essa é uma segunda intervenção e gera o desgaste normal adicional. A renovação da mão e o desgaste coletivo continuam limitados às cartas da mão.
- O goleiro pode cobrar com seu mapa cadastrado (inclusive se improvisado no gol); não há redutor posicional, teste de risco ou desgaste pela cobrança. Durante a reorganização para pênalti seu mapa aparece como carta somente de consulta; na escolha final, pode ser selecionado. A API retorna `penalty_preview.keeper_shooter` com `player` e `map`, somente ao atacante em sua vez. Os outros mapas e a conversão dos grids permanecem iguais.
- Expulsão do goleiro: remove definitivamente o atleta das zonas ativas. Se restarem menos de sete em campo, aplica WO imediatamente, sem cobrar o pênalti pendente. Caso contrário, o comando `replace_keeper` promove um atleta da mão a goleiro; recompõe-se a mão com um descarte escolhido (`replace_expulsion`) ou, se vazio, com a carta do topo do deck. A expulsão não é uma substituição: não entra reserva, não se gasta limite. O novo goleiro defende o pênalti, desde que tenha mapa conhecido; continua valendo o bloqueio de cobrança quando o mapa não foi cadastrado. A súmula registra `keeper_reassignment`; a escalação inicial não muda. Durante essa fase a Defesa é mostrada como indisponível, pois o gol está aguardando recomposição.
- A regra é identificada por `keeper_rules_version: 2`. Partidas iniciadas anteriormente, sem esse marcador, continuam com as regras antigas; rascunhos ainda não iniciados passam à regra nova ao iniciar. A importação aceita o novo estado de recomposição e escolhas do goleiro. Sem migração SQLite. Backups com os novos estados exigem dev.10 ou posterior.

Nenhuma alteração às regras de prorrogação ou disputa de pênaltis (commits 11 e 12).

**Validação:** 67 testes aprovados em seis execuções separadas (60 API, 7 interface). Chromium com API real via ponte de testes: seleção de ambos os goleiros, visualização e seleção do cobrador, regressão da mesa em 1366×768 e 1920×1080. A recomposição após expulsão foi testada pela API, inclusive restauração JSON/SQLite, não por um fluxo completo no navegador. `node --check web/app.js` aprovado.

## v0.9.0-dev.10.1 — Correção do Commit 10

A posse determina as ações de qualquer jogador ativo, inclusive o goleiro de ofício ou improvisado: com posse, **ATK ou CTRL**; sem posse, **DEF ou CTRL**. A Defesa permanente na zona do gol serve apenas para defender finalizações, não constitui uma ação de duelo. A API centraliza a lista de ações válidas e disponibiliza os valores ajustados das ações do atleta revelado; a interface usa essa lista e distingue a Defesa no gol dos atributos de duelo. Mantidos os redutores posicionais, a ordem de escolhas e as demais regras do Commit 10. Nenhuma migração necessária.

Validação específica da correção: 12 testes da API relacionados ao goleiro (incluindo quatro combinações de posse e ação no novo teste), um teste Chromium com API real via ponte e verificação de sintaxe JavaScript passaram. A execução integral da suíte não concluiu na primeira tentativa.


## v0.9.0-dev.11 — Commit 11: prorrogação opcional

**REGRA EM TESTE, proposta para playtest.** O manual experimental deixa o desempate em aberto; esta implementação não altera o Futebol XL consolidado nem o regulamento de competições.

- Por padrão a partida continua com dez rodadas. Na criação, `extra_time_enabled: true` habilita quatro rodadas extras, exclusivamente em caso de empate no fim da décima rodada. Se houver vencedor ou WO, não há prorrogação.
- `extra_time_minutes` aceita quatro inteiros (ex.: `[90,98,105,113]`). Se omitido ou nulo, o primeiro é o maior entre 90 e o último minuto-base regulamentar + 5; os seguintes são +8, +15 e +23 em relação ao primeiro. Intervalo mínimo de cinco minutos. Com a opção desabilitada, o campo deve ser nulo ou omitido.
- Dois tempos de duas rodadas. No início da prorrogação, a posse é sorteada uma única vez; no segundo tempo extra a equipe oposta recebe a bola. Reorganização das mãos antes de cada tempo extra, com as regras atuais de bola parada.
- Nenhum novo embaralhamento, reinício de desgaste, anulação de sanções ou reposição de reservas. Mantêm-se as zonas, condições físicas, cartões, jogadores expulsos, limite e contagem de substituições. Após cada rodada extra, inclusive a última, aplica-se o desgaste coletivo já obrigatório desde a rodada 8; sem compra e descarte. Gol não encerra antecipadamente a prorrogação.
- O placar acumulado inclui os gols dos tempos extras; `regulation_score` preserva o placar ao término normal da rodada 10. Se houver WO antes disso, o placar regulamentar não é inventado. O JSON de súmula registra `extra_time_played` e a configuração; os eventos de início e intervalo da prorrogação e fim regulamentar aparecem em ambos os formatos e na mesa. Os minutos dos eventos seguem a cronologia de minutos-base e lances existentes, não um novo relógio corrido.
- Ao final da rodada 14, empate permanece empate nesta versão. Disputa de pênaltis será objeto do Commit 12.
- Estados já iniciados e rascunhos antigos sem opção permanecem com dez rodadas. SQLite sem migração; exportação/importação de partidas extras compatível com dev.11, não com versões anteriores.

Na tela Nova partida, selecione **Prorrogação em caso de empate → Sim** e, opcionalmente, informe os quatro minutos. A preparação mostra a configuração; a mesa identifica 1º e 2º tempos extras. A interface de posse e as regras do goleiro permanecem as da dev.10.1.

Testes: quatro novos da API e um novo de interface (Chromium com ponte para API real). Testes cobrem empate e vencedor regulamentar, desativação, configuração inválida, continuidade após gol extra, restauração de backups JSON e SQLite, sorteio único, posse oposta, desgaste e eventos de súmula.


## v0.9.0-dev.12 — Commit 12: disputa de pênaltis opcional

**REGRA EM TESTE — proposta de desempate, complementar ao tempo regulamentar e à prorrogação da dev.11.** Não altera o pênalti durante a partida, o manual consolidado do Futebol XL nem o regulamento de gestão. Aguarda aprovação no playtest.

- Na criação de partida, `shootout_enabled: true` habilita a disputa após empate no último período configurado: rodada 10 sem prorrogação ou rodada 14 com prorrogação. Padrão `false`; se houver vencedor em campo ou WO, não se inicia a disputa. As duas opções são independentes.
- Sorteia-se uma vez quem cobra primeiro; as cobranças alternam entre equipes. Série inicial de até cinco por equipe, encerrada antes se a diferença for irrecuperável. Se houver empate após cinco de cada lado, segue-se uma cobrança por lado até haver diferença após igual número de cobranças. Não há gol de ouro nem limite artificial para as séries extras.
- Todos os atletas em campo ao término do jogo podem cobrar, inclusive goleiros, cartas na mão, no descarte e no deck. Reservas não utilizados, substituídos e expulsos não podem cobrar. A lista é ordenada por nome, sem mostrar a ordem secreta do deck. Cada atleta cobra uma vez antes de qualquer repetição; depois inicia-se novo ciclo. Se o número de atletas for diferente, a equipe maior escolhe atletas de linha para excluir da disputa até igualar os totais (não altera a escalação inicial, nem equivale a substituição ou expulsão). O goleiro atual permanece elegível e defende todas as cobranças.
- A resolução reutiliza os mapas de pênalti (4 × 6 e conversão de cartas antigas). Uma célula de acerto original é sorteada equiprovavelmente; defesa se coberta, gol caso contrário. Nenhum redutor, teste de Risco, desgaste, reorganização de mão ou substituição adicional. Mapa ausente ou incompatível impede a respectiva cobrança; não se inventa mapa alternativo. Confira os mapas de todos os potenciais cobradores e goleiros antes da partida. Se a disputa ficar sem cobrança válida, o usuário pode cancelar; não há desempate artificial, inclusive se todas as cobranças forem indefinidamente convertidas ou defendidas.
- A interface mostra o placar de campo separado do placar da disputa, quem cobra, os mapas dos atletas elegíveis (quatro por página) e o mapa do goleiro adversário. O vencedor e o placar da disputa aparecem também no histórico.
- `score` e `official_score` mantêm os gols em campo. `shootout.score` e `shootout.winner` registram resultado e vencedor do desempate; a lista `/matches` expõe `shootout_score` e `shootout_winner`. Não somar os gols da disputa aos gols da partida. As súmulas TXT/JSON incluem cada cobrança, a célula, o resultado, a ordem, os participantes e o vencedor. O minuto da disputa é uma referência pós-jogo (90' ou 120', ou último minuto registrado se posterior); o número da cobrança determina sua ordem, sem simular minutos corridos.
- Comandos versionados `shootout_reduce` e `shootout_kick`, ambos com `data.player`, aceitos apenas na vez e fase corretas. O estado integral é persistido; backups JSON/SQLite preservam o sorteio, as exclusões, a ordem de cobranças, os placares e o próximo jogador a cobrar. Sem migração SQLite. Estados antigos sem opção continuam funcionando; backups com disputa exigem dev.12 ou posterior.

Na tela **Nova partida**, selecione **Disputa de pênaltis em caso de empate → Sim**. Configure a prorrogação separadamente. Após o empate, use as cartas e mapas para escolher cada cobrador. A disputa aparece como fase própria e não modifica os minutos-base do jogo.

Validação: 65 testes anteriores da API, 4 novos de disputa (vitória antecipada, seleção e exclusões, restauração, morte súbita/ciclo, vitória regulamentar), 8 testes anteriores de interface e 1 novo de interface com Chromium e ponte para a API real. Total: 78 testes em execuções separadas. O teste visual da disputa cobre o formulário, a transição sem prorrogação, paginação, mapas 4 × 6, placar separado e primeira cobrança, em 1366 × 768; a disputa completa e a equalização foram verificadas pela API, não integralmente pelo navegador.

## v0.10.0-dev.01 — Commit 01: cadastro de competições

**PLAYTEST / alteração administrativa.** Base exata: `0.9.0-dev.12`. Implementação do primeiro item do roadmap aceito, sem alteração de regras consolidadas nem do motor de partidas. Todas as competições deste módulo são pontos corridos; nenhuma operação gera confrontos. Não há grupos, confrontos, tabelas, resultados vinculados, títulos ou retrospectos nesta entrega.

### Interface

1. Abra **Competições → + Nova competição** e informe nome e descrição opcional.
2. Use **Abrir edições → + Nova edição**. Informe temporada/identificador textual e os pontos por vitória, empate e derrota. O padrão editável é 3–1–0.
3. Na edição, use **Selecionar participantes** e marque as equipes cadastradas. É possível começar sem participantes. Salvar novamente a mesma seleção mantém os IDs. Desmarcar remove explicitamente a participação. Alterar os dados da edição não modifica participantes.
4. Crie outra edição da mesma competição para outra temporada. A identidade e seleção de cada edição são independentes.
5. Exclusão exige confirmação na interface: uma edição com participantes não pode ser excluída; uma competição com edições não pode ser excluída. Remova as dependências explicitamente. Não se excluem equipes nem partidas nessas operações.

### API (exemplos fictícios)

| Método e rota | Corpo / retorno |
|---|---|
| `GET /competitions` | Lista competições |
| `POST /competitions` | `{"name":"Liga de teste","description":null}` |
| `GET /competitions/{cid}` | Competição com lista `editions` |
| `PATCH /competitions/{cid}` | `{"name":"Novo nome"}` ou descrição |
| `DELETE /competitions/{cid}` | Bloqueia se houver edições |
| `GET /editions?competition_id={cid}` | Lista edições; filtro opcional |
| `POST /editions` | `{"competition_id":"ID","season":"1872","points_win":3,"points_draw":1,"points_loss":0}` |
| `GET /editions/{eid}` | Edição e `participants` |
| `PATCH /editions/{eid}` | Alterar `season` e/ou pontos; vínculo com competição imutável |
| `DELETE /editions/{eid}` | Bloqueia se houver participantes |
| `GET /participations?edition_id={eid}` | Registros com `id`, `edition_id`, `team_id`; filtro opcional |
| `PUT /editions/{eid}/participants` | `{"team_ids":["ID_EQUIPE_A","ID_EQUIPE_B"]}`; substitui seleção, preservando IDs mantidos |

Criação retorna 201; consultas/alterações/exclusões, 200. Referência inexistente 404, edição repetida na mesma temporada ou exclusão bloqueada 409, dados inválidos 422. IDs de competição e edição não mudam. Escolhas técnicas: temporada textual não vazia (uma edição por par competição/temporada; comparação exata, após aparar espaços), nome não vazio, descrição opcional, pontos inteiros não negativos (booleanos e decimais rejeitados). Participação possui ID próprio e restrição única `(edition_id, team_id)`; remoção seguida de nova inscrição cria novo ID. Não há estado de encerramento, critérios de desempate nem regras de remoção após resultados (reservados aos próximos commits). A competição textual de partidas antigas e novas permanece como antes; não há FK ou associação automática pelo nome.

### Atualização, backup e rollback

- Com o servidor antigo parado, guarde uma cópia do banco v0.9 (`data/tiki.sqlite3` ou caminho `TIKI_DB`) e do programa antigo. Extraia esta versão em outra pasta; copie o banco para `data/tiki.sqlite3` ou configure `TIKI_DB` para uma cópia. Execute `python main.py`.
- A abertura cria apenas `competitions`, `editions` e `participations` se ausentes, com FKs e unicidade. A migração é idempotente; mantém o esquema e conteúdo das cinco tabelas anteriores, inclusive estados de partidas ativas. Não popula dados de Englaland. A migração histórica de transferências continua disponível.
- A exportação administrativa JSON passa a `schema_version: 2`, com as três categorias novas. Exportação SQLite completa inclui as novas tabelas. Escopos JSON adicionais: `competitions`, `editions`, `participations` (importar dependências antes: equipes, competições, edições, participações). A tela **Importar / exportar** lista as categorias e seus totais. Súmulas não mudam.
- JSON esquema 1 e SQLite das cinco tabelas antigas continuam aceitos. Merge mantém registros novos locais não presentes no backup legado. Replace integral de backup antigo deixa as novas categorias vazias: a tela avisa, exige confirmação e cria backup automático pré-importação. Preview não altera dados; conflitos, duplicidade e referências órfãs abortam toda a transação. Nunca se executa SQL enviado no arquivo.
- Para voltar à dev.12, use a cópia do banco **anterior à migração** com a versão antiga. Não use um backup administrativo esquema 2 na dev.12, nem suponha que esta entenda as tabelas novas. Exporte os dados da dev.01 antes de voltar; registros criados após a migração não estarão na cópia anterior.

### Testes

`python -m unittest discover -s tests -p 'test_api.py' -v`, `python -m unittest discover -s tests -p 'test_competitions.py' -v`, `node --check web/app.js`; executar também separadamente cada `test_*_ui.py` (Playwright/Chromium opcionais). Resultados e limitações em `docs/VALIDACAO_DEV_01.md`. O roadmap atualizado e o contexto de transição ficam em `docs/transition/`.


## v0.10.0-dev.02 — Commit 02: grupos e participantes

**PLAYTEST / alteração administrativa.** Base: `0.10.0-dev.01` aprovada pelo usuário ao solicitar o próximo commit. Grupos são uma organização visual da edição; não alteram regras de partida, identidade do clube ou da participação. Sem confrontos ou classificação automática nesta etapa.

### Uso na interface

1. Abra **Competições → Abrir edições**. Selecione os participantes já cadastrados, como na dev.01.
2. Na edição, use **+ Novo grupo**. Informe o nome e a ordem visual (inteiro não negativo; ordem menor aparece antes). Não são gerados participantes ou jogos.
3. Os clubes inscritos começam em **Sem grupo**. Use **Mover [nome do clube]** para selecionar um grupo da mesma edição ou retornar a Sem grupo. Salve. A equipe aparece uma única vez, na nova lista.
4. **Editar grupo** permite alterar nome e ordem sem mover clubes. Nomes de grupos não podem se repetir na mesma edição, ignorando maiúsculas/minúsculas; edições diferentes são independentes.
5. Expanda **Histórico de movimentações** para consultar equipe, origem, destino, ordem de registro daquela participação e momento de registro. A primeira alocação também é registrada. Salvar o grupo atual não acrescenta movimento. Grupos renomeados aparecem no histórico pelo nome atual (IDs estáveis). As datas são registros administrativos, não semanas esportivas.
6. **Excluir grupo** exige confirmação e só funciona se nunca houve movimento para/dele. A seleção de participantes continua editável; desmarcar um clube com histórico de grupo é bloqueado, mesmo depois de retornar a Sem grupo. A edição só pode ser excluída sem grupos e sem participantes. Nenhum histórico é eliminado implicitamente.

### API e modelo

| Método e rota | Corpo / retorno |
|---|---|
| `GET /competition_groups?edition_id={eid}` | Grupos; filtro opcional, ordenados por ordem visual, nome e ID |
| `POST /competition_groups` | `{"edition_id":"ID_EDICAO","name":"Grupo A","visual_order":0}`; retorna 201 |
| `PATCH /competition_groups/{gid}` | `{"name":"Grupo Final","visual_order":1}`; edição imutável |
| `DELETE /competition_groups/{gid}` | Exclui grupo sem histórico; dependências geram 409 |
| `PUT /participations/{pid}/group` | `{"group_id":"ID_GRUPO"}` ou `{"group_id":null}`; retorna participação com ID original e grupo atual |
| `GET /group_moves?participation_id={pid}&edition_id={eid}` | Histórico, filtros opcionais; ordenado por participação e sequência |
| `GET /participations?edition_id={eid}` | Acrescenta `group_id` (ID ou null) ao retorno anterior |
| `GET /editions/{eid}` | Acrescenta `groups` e `group_id` nos participantes; também no retorno de criar/editar edição/selecionar participantes |

IDs inexistentes 404; grupo de outra edição e valores inválidos 422; nomes duplicados e exclusões protegidas 409. A identidade única `(edition_id, team_id)` continua na tabela de participações. Grupo tem ID próprio, edição, nome, `visual_order`. O histórico tem ID, `participation_id`, `from_group_id`, `to_group_id`, `sequence` (1, 2, … para cada participação), `created_at` com fuso horário. O grupo atual é uma projeção da última movimentação, e `null` representa ausência de grupo. É a única fonte de pertencimento, sem coluna redundante que possa divergir. Mover não altera a linha original de participação. Não há campos de pontos acumulados, agenda ou classificação nesta versão; a futura tabela deverá derivar os dados pela identidade estável da participação.

### Atualização e portabilidade

- Pare o servidor dev.01, faça cópia do programa e do banco `data/tiki.sqlite3` (ou `TIKI_DB`), extraia dev.02 em pasta separada e copie o banco anterior. Execute `python main.py`. Não apague a cópia anterior.
- Migração aditiva e idempotente: `competition_groups` e `group_moves` são criadas se ausentes, com FKs e unicidade. As oito tabelas dev.01 permanecem intactas. As participações antigas aparecem sem grupo; não se inventa alocação nem movimentação retroativa.
- JSON administrativo esquema **3**; SQLite completo com dez tabelas. Backups JSON 1/2 e SQLite v0.9/dev.01 continuam aceitos. No JSON, `participations` conserva o registro base; consulte `group_moves` para derivar o grupo atual (última sequência). A API de consulta já apresenta `group_id`. Para importar categorias separadamente: `teams`, `competitions`, `editions`, `participations`, `competition_groups`, `group_moves` (ou use backup integral). Importação parcial do histórico exige dependências existentes e cadeia contínua; não cria grupos por inferência.
- Preview não grava; merge idêntico não duplica; conflito, referência órfã, grupo de edição errada ou sequência descontínua abortam integralmente. Replace de backup antigo elimina grupos e histórico atuais somente após confirmação e backup prévio, conforme procedimento existente. Merge de backup antigo preserva os grupos locais.
- Rollback para dev.01: restaure a cópia do banco e programa anteriores à migração. Não use backups esquema 3 na versão antiga; guarde também o backup da dev.02 antes de retornar. A cópia antiga não contém as alterações feitas depois da atualização.

### Testes e limites

Execute `python -m unittest discover -s tests -p 'test_groups.py' -v` e `python -m unittest discover -s tests -p 'test_groups_ui.py' -v`, além das suítes anteriores e `node --check web/app.js`. Resultados em `docs/VALIDACAO_DEV_02.md`. Os nomes e dados de teste são sintéticos. Nenhuma regra consolidada foi substituída. O próximo commit (03 — cadastro manual de confrontos) depende da aprovação da dev.02.

## v0.10.0-dev.03 — Commit 03: cadastro manual de confrontos

**PLAYTEST / extensão administrativa.** Base: dev.02 aprovada ao solicitar o próximo commit. Nenhuma regra esportiva é substituída. Nenhuma partida, turno, chave ou calendário é gerado automaticamente. Não há resultado oficial, placar, botão Jogar, vínculo a partida, título ou classificação nesta etapa.

### Uso

1. Abra **Competições → Abrir edições**, escolha a edição e inscreva no mínimo dois clubes. Na seção **Confrontos**, clique **+ Novo confronto**.
2. Escolha mandante e visitante distintos entre os participantes, independentemente de grupo. Informe, se desejar, rodada (rótulo textual), semana (inteiro positivo), data (civil AAAA-MM-DD), observações e situação. Salve. Pode cadastrar outro confronto com o mesmo par, inclusive com o mesmo mando, sem limite ou geração automática.
3. Filtre por rodada, clube (qualquer mando) e situação. Os filtros se combinam dentro da edição e permanecem na sessão enquanto válidos. Rodada não preenchida aparece como travessão. A listagem é ordenada por semana conhecida primeiro, depois data conhecida, rótulo e ID, apenas para consulta; não é uma cronologia de resultados oficiais.
4. Use **Editar confronto** para corrigir mandos, dados de agenda e situação. Cancelado continua cadastrado e pode ser reagendado. Use **Excluir confronto** com confirmação para remover um registro de agenda. Não se altera nenhuma partida do motor.
5. Trocar o grupo de um inscrito preserva a agenda. A remoção de um participante com confronto (mesmo cancelado) é bloqueada; exclua os confrontos correspondentes primeiro. As proteções anteriores de histórico de grupos continuam válidas.

### API e persistência

| Rota | Operação |
|---|---|
| `GET /fixtures?edition_id=ID&team_id=ID&round=R1&status=scheduled` | Listagem, filtros opcionais combináveis |
| `POST /fixtures` | Criação, retorna 201 e ID próprio |
| `GET /fixtures/{fid}` | Consulta individual |
| `PATCH /fixtures/{fid}` | Edição parcial; ID e edição imutáveis |
| `DELETE /fixtures/{fid}` | Exclui explicitamente registro sem resultado |

Exemplo sintético de corpo de criação:

```json
{"edition_id":"ID_EDICAO","home_team_id":"ID_A","away_team_id":"ID_B","round":"R1","week":5,"date":null,"notes":null,"status":"scheduled"}
```

`round`, `week`, `date`, `notes` são opcionais e aceitam null; `status` é `scheduled` (default) ou `cancelled`. Semana: 1 a 2147483647, sem teto esportivo específico imposto; booleanos não são aceitos. Data civil deve ser válida no calendário ISO; para campanhas fictícias use rodada/semana e deixe data nula. Não se exige data para agendar nem se interpreta rodada como geração automática. Não há unicidade por par, rodada ou data; o ID é a identidade. IDs de edição/confronto inexistentes: 404; valores inválidos ou clube fora da edição: 422; remoção de inscrição/edição com dependência: 409. Confrontos permanecem em tabela independente, com FKs compostas para `(edition_id, team_id)` da participação, sem grupo armazenado. Como todos os confrontos da dev.03 não têm resultado, todos podem ser editados ou excluídos; a proteção de resultados será tratada no commit próprio.

### Atualização e backups

Pare a dev.02, preserve o programa e faça cópia de `data/tiki.sqlite3` (ou arquivo indicado por `TIKI_DB`). Extraia a dev.03 em pasta separada, copie o banco e execute `python main.py`. A migração cria apenas `fixtures` e índice; não altera dados existentes. Abra o servidor duas vezes se quiser verificar a idempotência. A agenda começa vazia, sem inferência de partidas antigas.

Backup administrativo JSON esquema **4**, leitura 1–3. SQLite completo passa a onze tabelas. A categoria `fixtures` é exportável isoladamente; para importação parcial, importe primeiro equipes, competições, edições e participações. Grupos não são requisito para confrontos. Preview sem gravação, merge idempotente por ID, conflito/referência inválida abortam tudo. Restore integral legado substitui a agenda por vazio apenas com confirmação e backup prévio; merge legado preserva a agenda local. Para rollback, encerre a dev.03 e restaure o programa e banco pré-migração dev.02; guarde também backup da dev.03, pois registros novos não estarão no banco anterior.

### Testes

Execute `python -m unittest discover -s tests -p 'test_fixtures.py' -v`, `python -m unittest discover -s tests -p 'test_fixtures_ui.py' -v`, suítes anteriores e `node --check web/app.js`. Veja `docs/VALIDACAO_DEV_03.md` e `docs/test-logs/dev03/`. O Commit 04 só começa após aprovação explícita da dev.03.


## v0.10.0-dev.04 — Commit 04: histórico esportivo e resultados manuais

Na edição da competição, use **Registrar resultado** na agenda de um confronto agendado. Informe o placar oficial; os clubes e edição já estão vinculados. A linha aparece como Concluído, com placar e detalhes; o filtro de situação inclui Concluído. Para corrigir ou excluir, use as ações próprias e confirme. Ao excluir o resultado, o confronto permanece agendado. Não se cria partida do motor.

Para cadastrar um jogo histórico sem confronto, inclusive amistoso, abra **Partidas e histórico → + Resultado manual**. Selecione clubes existentes e, opcionalmente, uma edição (ambos devem estar inscritos). Nome histórico da competição, temporada, semana, data, ordem esportiva, estádio, árbitro e observações podem ser preenchidos conforme as fontes disponíveis. Não é obrigatório cadastrar árbitros ou atletas fictícios. O histórico manual aparece em painel separado do histórico de partidas do motor. Não recadastre manualmente um jogo já jogado que pretende vincular no Commit 05.

### Gols e sanções individuais

Use **+ Adicionar evento** para registrar cada gol, gol contra, amarelo, vermelho ou advertência verbal. Selecione a equipe que o atleta representava naquele jogo e um jogador cadastrado, ou digite o nome histórico sem vínculo ao cadastro. Minuto (inteiro não negativo) e observações são opcionais. O jogador selecionado preenche o nome, que é preservado como snapshot; a equipe atual não determina a equipe histórica. É possível lançar vários gols e cartões do mesmo atleta. No gol contra, o gol é creditado ao adversário do atleta. Em expulsão por segundo amarelo, registre dois amarelos e um vermelho, em eventos separados. Não há dedução de suspensões nem efeitos físicos.

Os totais por equipe são opcionais, independentes da cobertura dos eventos individuais: vazio/null = desconhecido; zero = ausência confirmada. Se todos os cartões estiverem identificados, o botão **Usar eventos como totais de cartões** preenche os quatro totais. Se só parte dos autores for conhecida, mantenha o total informado pela fonte ou desconhecido. Não há obrigação de que o número de eventos seja igual ao total, mas não pode excedê-lo. Advertências verbais não entram nos cartões. Gols identificados não podem exceder o placar em campo quando conhecido.

Placar oficial, placar em campo (especialmente WO), placar regulamentar e disputa de pênaltis são separados; gols da disputa não integram os eventos de gol da partida. Se não houver WO, o placar em campo, quando fornecido, deve ser igual ao oficial. A disputa exige empate em campo e vencedor. WO pode ter placar em campo desconhecido. Não se presume cronologia ausente: temporada e ordem explícita, semana ou data ordenam os registros; referências diferentes na mesma temporada não são necessariamente comparáveis, use ordem explícita uniforme quando necessário. Temporadas numéricas são ordenadas numericamente; rótulos não numéricos, lexicalmente; faltas de informação aparecem sinalizadas.

### API

`GET /results` (filtros opcionais `edition_id`, `team_id`, `fixture_id`); `GET /results/{rid}`; `POST /results`; `PATCH /results/{rid}?confirm=true`; `DELETE /results/{rid}?confirm=true`. Exemplo fictício, substitua IDs pelos seus:

```json
{
  "home_team_id": "ID-A",
  "away_team_id": "ID-B",
  "official_score": {"home": 2, "away": 1},
  "season": "1872",
  "week": 5,
  "yellow_cards": {"home": 1, "away": null},
  "events": [
    {"side": "home", "type": "goal", "player_name": "Atleta histórico", "minute": 12},
    {"side": "home", "type": "yellow_card", "player_name": "Atleta histórico", "minute": 40}
  ]
}
```

Campos opcionais: `fixture_id`, `edition_id`, `competition_name`, `season`, `week`, `date`, `sport_order`, `field_score`, `regulation_score`, `shootout_score`, `wo`, `yellow_cards`, `red_cards`, `events`, `stadium`, `referee`, `notes`. O evento admite `player_id`, `minute`, `notes` opcionais; `side`, `type`, `player_name` obrigatórios. Tipos: `goal`, `own_goal`, `yellow_card`, `red_card`, `warning`. `origin` é `manual` e `match_id` permanece null neste commit. Se houver confronto, a edição e os mandos devem coincidir; resultado único por confronto, sem resultado em confronto cancelado. IDs históricos de jogadores são snapshots sem FK ao elenco atual, validados para novas seleções e preservados após exclusão. Não se altera energia, lesão, risco, elenco ou estado de partida. Proteção contra exclusão de confronto/inscrição vinculada e alteração de mando/situação incompatível. Sem classificação, títulos, retrospectos automáticos, vinculação ao motor ou geração de agenda nesta etapa.

### Migração e rollback

Encerre a dev.03, copie o banco (`data/tiki.sqlite3` ou `TIKI_DB`) para um local seguro e mantenha a pasta antiga. Extraia a dev.04 separadamente, copie o banco e execute `python main.py`. Migração aditiva e idempotente: nova tabela `results` e índice, sem inventar resultados. O backup JSON usa esquema **5** (leitura 1–4) e a categoria `results` pode ser exportada isoladamente. O SQLite completo contém doze tabelas. Importe equipes, competições, edições, inscrições e confrontos antes dos resultados, se usar categorias separadas. Merge preserva dados não contidos no backup, preview não grava, conflitos abortam, replace integral exige confirmação e cria backup; restore de legado confirmado esvazia os novos resultados. Rollback para dev.03 exige o banco pré-migração; preserve também uma cópia dev.04 para não perder registros manuais.

Validação: `python -m unittest discover -s tests -v`, `node --check web/app.js`; veja `docs/VALIDACAO_DEV_04.md` e `docs/test-logs/dev04/`. Etapa incremental, não commit Git. Aguardando aprovação para Commit 05.


## v0.10.0-dev.04.1 — Complemento do Commit 04: escalações históricas

Em **Partidas e histórico → + Resultado manual**, ou **Competições → Edição → Confrontos → Registrar resultado**, expanda **Escalações históricas (opcionais)**. Há quatro listas independentes: titulares e reservas do mandante e do visitante. Use `+ Adicionar titular` / `+ Adicionar reserva`, selecione um jogador cadastrado (de qualquer equipe atual) ou digite um nome histórico livre, e salve. A ordem de inclusão é mantida. A lista pode ser parcial, sem imposição dos limites da escalação jogável. Marque a lista como informada mesmo se estiver vazia; desmarcá-la mantém a informação desconhecida ao salvar. Consulte a escalação em Gols, cartões e detalhes; use Corrigir resultado para modificar, com a confirmação anterior.

Dados permanecem históricos: nomes e IDs opcionais são snapshots, independentes do elenco atual. Um ID não pode aparecer duas vezes na mesma partida (inclusive em lados diferentes ou titular/reserva); nomes livres repetidos na mesma equipe são rejeitados, sem distinguir caixa. Homônimos com IDs distintos são permitidos. Nome livre e ID não são automaticamente conciliados por texto. A escalação não é inferida pelo elenco atual nem pelos autores dos eventos; um gol/cartão pode ser informado sem conhecer a lista completa. Nenhum efeito físico, escalação padrão, contrato ou suspensão é alterado. Nenhuma formação, posição, substituição ou minuto de participação é inferido.

### API e armazenamento

Os endpoints `/results` e `/results/{rid}` permanecem. Campo opcional `lineups` no objeto resultado (exemplo parcial):

```json
{
  "lineups": {
    "home": {
      "starters": [{"player_id": "ID-CADASTRADO", "player_name": "Nome histórico"}],
      "reserves": [{"player_name": "Reserva antigo"}]
    },
    "away": {
      "starters": null,
      "reserves": []
    }
  }
}
```

Cada entrada exige `player_name` não vazio; `player_id` é opcional. `null` significa lista desconhecida; `[]` lista explicitamente vazia; lista com nomes pode ser parcial. Não há marcador de completude além da distinção desconhecida/vazia. PATCH sem `lineups` preserva as listas; PATCH com `lineups` substitui o objeto completo, portanto envie as quatro listas que deseja conservar. IDs já presentes no resultado podem continuar mesmo após exclusão do atleta; novas seleções de IDs exigem cadastro existente. Importação aceita snapshots com nomes e IDs históricos, mesmo sem cadastro atual.

### Migração e rollback

Pare o servidor, copie `data/tiki.sqlite3` (ou `TIKI_DB`) antes da atualização, extraia a dev.04.1 em pasta separada e copie o banco. Execute `python main.py`. Nenhuma tabela nova: migração idempotente do JSON de `results`, adicionando `lineups` desconhecidas aos resultados antigos; mantém todos os outros dados. Backup administrativo JSON esquema 6, leitura 1–5; o SQLite tem as mesmas tabelas e a importação usa os mesmos validadores. Exportação parcial de `results` inclui escalações. Restore integral de um backup antigo pode substituir listas já preenchidas por desconhecidas; requer confirmação e backup automático. Para voltar à dev.04 use a cópia pré-migração, não o banco atualizado; preserve separadamente o backup mais recente para evitar perda de escalações.

Testes: `python -m unittest discover -s tests -v`; `node --check web/app.js`. Relatório `docs/VALIDACAO_DEV_04_1.md`, logs `docs/test-logs/dev04_1/`. Complemento administrativo solicitado expressamente; nenhuma regra esportiva substituída. Commit 05 não iniciado, aguardando aprovação desta revisão.
