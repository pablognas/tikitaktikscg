# Especificação funcional — v0.10.0: competições e história esportiva

**Status:** requisitos expressos pelo usuário e plano aceito em 27/12/2026. Nenhuma implementação nesta etapa de transferência. As decisões adicionais da proposta são identificadas abaixo; não são regras consolidadas do Futebol XL ou da gestão 1872.

## 1. Requisitos expressos (obrigatórios)

- Organizar competições com clubes cadastrados, escolhendo os participantes e os confrontos manualmente.
- **Todas as competições deste módulo são tratadas como pontos corridos. Nunca gerar confrontos automaticamente.** Não impor calendário, turno/returno, equilíbrio de mandos, quantidade igual de jogos ou chaves eliminatórias.
- Permitir vários grupos em uma mesma competição. Não assumir que clubes só enfrentam adversários do seu grupo: confrontos intragrupo e intergrupo são igualmente válidos.
- Permitir que clubes mudem de grupo na mesma edição sem perder pontos ou qualquer outra estatística acumulada. A pontuação pertence à participação do clube na edição, não ao grupo.
- Tabelas calculadas automaticamente com PTS, J, V, E, D, GP, GC, SG, CA, CV e retrospecto dos últimos cinco jogos.
- Home própria de cada clube com nome, elenco, títulos e links aos retrospectos dos confrontos contra outros clubes.
- Adicionar partidas diretamente ao histórico sem precisar jogar novamente partidas e competições já ocorridas.
- Entregar incrementalmente, um commit por vez, com testes e aprovação antes de avançar.

**Complemento solicitado expressamente na dev.04.1:** permitir escalações históricas de titulares e reservas de ambos os clubes, com identificação histórica dos atletas. Informação opcional, inclusive parcial; não inferir nomes ou participação pelo elenco atual.

## 2. Modelo de domínio proposto

Os nomes de tabelas e endpoints abaixo são **sugestões de arquitetura**, não contratos já existentes. Escolher os nomes definitivos no commit correspondente, documentá-los e manter compatibilidade com a API atual. Não implementar antecipadamente todo o esquema.

| Entidade | Identidade e conteúdo |
|---|---|
| Competição | ID estável, nome, campos descritivos opcionais; identidade reutilizável por temporadas |
| Edição | ID, competição, temporada/identificador de edição, configurações de pontos, estado e critérios de ordenação; distinguível de outras edições com mesmo nome |
| Participação | Chave única (edição, clube); equipe do cadastro existente; grupo atual opcional; nunca usar (grupo, clube) como identidade da participação |
| Grupo | ID próprio vinculado à edição, nome, ordem visual; grupo não armazena pontos |
| Mudança de grupo | Participação, origem/destino, momento/ordem do registro; histórico de movimentações |
| Confronto agendado | ID, edição, mandante/visitante participantes, rodada ou semana/data esportiva opcional, observações, situação; não exigir grupo igual |
| Resultado oficial | ID, confronto opcional, edição opcional, clubes, data/ordem esportiva, placar oficial, cartões, dados opcionais, origem manual ou jogada, referência opcional à partida do motor |
| Título | Clube, competição/edição opcional, nome histórico e temporada, origem/observações; registro explícito |

Uma competição pode começar sem grupos (tabela geral), sem participantes ou sem confrontos, conforme etapa do cadastro. Grupo é dimensão de visualização; mover um participante não recria sua identidade, não edita resultados e não muda pontuação. Se for necessário remover participantes, impedir que a operação apague resultados históricos silenciosamente; definir política quando a funcionalidade for implementada.

Resultado histórico pode existir sem edição vinculada (amistoso ou registro antigo). Uma copa histórica pode ser nomeada no histórico e nos títulos, sem que o sistema precise simular chaves ou alterar seu regulamento histórico. Não criar elencos ou árbitros fictícios para preencher lacunas.

## 3. Confrontos e resultados

### Cadastro manual

Selecionar dois clubes distintos inscritos na edição. Permitir escolher qualquer mando; permitir o mesmo par de clubes em vários confrontos deliberadamente cadastrados (não impor unicidade por par). Identidade do confronto é seu ID. Rodada/semana são rótulos ou valores de agenda, não geradores de partidas. Alterar grupos nunca deve alterar confrontos. Oferecer filtros por rodada, clube e estado.

Para um confronto sem resultado, oferecer, em commits distintos:

1. Registrar resultado manual (sem partida do Card Game).
2. Jogar partida usando a preparação e o motor existentes, com mandos preenchidos e vínculo inequívoco ao confronto.

### Fonte única de resultados

Proposta: módulo `history.py` como fonte comum de resultados, consumido por `statistics.py` e `competitions.py`. Não somar diretamente a lista de partidas do motor com a lista de resultados históricos: isso duplicaria jogos vinculados. Garantir unicidade de resultado oficial por confronto e de associação por `match_id`. Não inferir correspondência por nome, data ou placar; vincular partidas antigas por seleção explícita do usuário. A vinculação deve validar mandos e clubes, estado encerrado e compatibilidade da edição. Repetir a vinculação idêntica não duplica dados; colisões diferentes exigem resolução explícita.

Partidas agendadas, rascunhos, ativas ou canceladas não contam na classificação. A finalização de jogo vinculado deve gerar exatamente um resultado na mesma transação de persistência do encerramento; falhas devem ser atômicas. Não alterar desgaste por resultado manual, histórico ou vinculação retroativa. Correção/exclusão de resultado recalcula estatísticas a partir da fonte, sem deltas manuais.

**Decisão operacional implementada na dev.05 (para validação em playtest):** excluir uma partida do motor desvincula e preserva seu resultado oficial; a exclusão posterior do resultado exige uma segunda confirmação explícita. A partida cancelada libera a reserva do confronto sem criar resultado. A migração deriva resultados avulsos por ID de partidas encerradas, sem associação inferida a edições. Se houver resultado manual no confronto, a vinculação de uma partida antiga exige confirmação de substituição integral.

**Ponto de atenção original do Commit 05:** se excluir uma partida do motor vinculada a resultado, deve ficar claro se também se exclui o resultado oficial ou se ele é desvinculado e preservado como registro histórico. Proteger contra inconsistência com política explícita e confirmação; nunca remover resultado ou duplicá-lo por efeito colateral não anunciado. Preservar o comportamento anterior de não reverter condições físicas.

### Campos de registro manual (proposta)

Obrigatórios: clubes distintos, placar de ambos os lados (inteiros não negativos), ordem esportiva suficiente para o retrospecto. Edição/confronto, nome histórico da competição, temporada, semana/data, cartões amarelos e vermelhos por lado, estádio, árbitro, autores de gols e observações conforme disponibilidade. Os campos opcionais não exigem cadastros históricos inexistentes. Placar regulamentar, prorrogação, WO e disputa de pênaltis podem ter informação separada; não somar pênaltis de desempate a gols. Evitar inventar datas ou cartões.

A ordem deve seguir a cronologia esportiva, não o instante de inserção. Para o calendário ficcional de Englaland, ano/temporada e semana podem ser mais úteis que data civil. Definir uma chave estável de ordenação (por exemplo temporada, semana/ordem, desempate por ID ou ordem explicitamente informada); quando a ordem é desconhecida, sinalizar e permitir correção, sem fingir certeza. Manter o histórico de amistosos sem competição na home e no retrospecto geral.

## 4. Classificação e estatísticas

Uma linha por participante na edição, inclusive zero jogos. Derivar a partir dos resultados oficiais pertencentes à edição, independentemente do grupo atual ou do grupo na data da partida.

| Campo | Cálculo |
|---|---|
| J | V + E + D |
| V/E/D | Comparação do placar oficial de campo (incluindo prorrogação quando jogada) |
| PTS | V × pontos_vitória + E × pontos_empate + D × pontos_derrota |
| GP/GC | Soma dos gols pró e contra oficiais, sem gols da disputa |
| SG | GP − GC |
| CA/CV | Soma de cartões por equipe, com indicação de cobertura incompleta |
| Últ. 5 | Até cinco resultados válidos mais recentes por data/ordem esportiva, exibidos do mais antigo ao mais recente, V/E/D |

**Propostas complementares aceitas como parte do plano, sujeitas a validação:** configuração por edição de pontos por vitória/empate/derrota (sugestão de default 3–1–0, não regra universal; permitir 2–1–0). Critérios de desempate configuráveis: referência inicial pontos, vitórias, saldo, gols pró, confronto direto, menos amarelos, menos vermelhos. Não confundir ranking determinístico de apresentação (ex. nome/ID) com desempate esportivo oficialmente resolvido. Definir e testar confronto direto em empate de três ou mais clubes (minitabela; política de reaplicação a subgrupos e ausência de confrontos) antes de declarar implementado. Cartões desconhecidos não são zeros: mostrar subtotal conhecido e cobertura de dados (p.ex. 3 CA em 2 de 4 jogos), evitar conceder vantagem indevida por falta de informação. Explicitar a política de desempate quando cartões faltam; proposta conservadora: não desempatar com dados incompletos.

Outras decisões propostas:

- Vitória em disputa de pênaltis: empate nas estatísticas de campo, vencedor e placar da disputa separados.
- WO: usar `official_score`; não contar duas vezes placar em campo e placar oficial.
- Segundo amarelo seguido de vermelho: contar os dois amarelos da partida e o vermelho (1 evento por cartão); conferir eventos reais, não inventar cartão a partir de advertência verbal.
- Últimos cinco jogos da edição: somente daquela edição, inclusive intergrupos. Na home: todas as competições e amistosos; no retrospecto direto: só entre os dois clubes, respeitando filtros.
- Classificação geral e por grupo são visualizações do mesmo agregado; posição é calculada dentro da visualização e todos os totais permanecem iguais.

Não implementar métricas econômicas, IPC/CIL/CIC, RIS, premiações, acesso/rebaixamento, contratos ou suspensões automáticas neste ciclo.

**Decisão operacional implementada na dev.06 (para validação em playtest):** desempates configuráveis por edição, sempre com pontos em primeiro lugar. Minitabela de confronto direto por pontos/saldo/gols pró, aplicada uma vez ao bloco empatado quando todos os pares têm igual número positivo de jogos. Se não houver cobertura balanceada, omitir o critério nesse bloco. Omitir critério de cartões quando algum membro do bloco tiver total desconhecido para aquele tipo. Prosseguir aos critérios seguintes, sem resolver empate por nome/ID. Subtotais incluem eventos identificados em jogos de total desconhecido, com cobertura sinalizada. Últimos cinco usam a chave histórica de ordenação; jogos sem ordem esportiva (inclusive no confronto vinculado) ficam fora do retrospecto e sinalizados, mas entram nos totais. Referências mistas ou ambíguas são sinalizadas. Classificação geral e por grupo recalculadas sobre os mesmos agregados, sem títulos automáticos.

### Exemplo de aceitação (fictício)

Grupo A: A, B; grupo B: C, D. Resultados manuais: A 2–1 B; C 0–2 D; A 1–1 C; B 3–0 D; A 2–0 D; C 0–0 B. Com 3–1–0, A = 7 pts, 3J, 2V, 1E, 0D, 5GP, 2GC, +3SG. Mover A para B: manter exatamente os mesmos totais e seus últimos resultados V/E/V. Não gerar novo confronto. Corrigir A 2–0 D para 0–0: A = 5 pts, 1V, 2E, 3GP, 2GC, +1SG. Recalcular D também. Exemplo somente para teste, nunca inserir na campanha real.

## 5. Títulos e encerramento

Encerramento manual de edição, com sugestão de campeão a partir da classificação e confirmação explícita. Não atribuir título ao líder automaticamente em competição ativa. Registro manual de títulos históricos, com ou sem edição recriada (por exemplo Englaland Cupp 1870). Não duplicar título decorrente da mesma edição se houver registro manual anterior; estabelecer política de unicidade e correção. Mudança posterior de classificação não reatribui automaticamente campeão. Se edição encerrada precisar correção, definir reabertura/ajuste explícito, sem apagar história por acidente.

## 6. Home dos clubes e confrontos diretos

Home acessível pela lista de equipes. Exibir nome e dados institucionais existentes, elenco atual em ordem GOL/DEF/MEI/ATA, atributos, link de edição/escalação, títulos agrupáveis por competição/temporada, participações e partidas agendadas, totais históricos e últimos cinco jogos. Evitar imagens e escudos inventados; usar iniciais se não houver ativo cadastrado.

**Ampliação solicitada no Commit 08:** perfil do clube com cores, estádio e caixa editáveis manualmente; estatísticas gerais, coletivas (V/E/D, maiores vitória/derrota etc.) e individuais (artilharia, partidas, cartões, gols sofridos etc.) filtráveis por competição. Home de jogadores com estatísticas da carreira e filtros simultâneos de clube e competição. Na implementação, os totais são derivados de `results` e os registros individuais usam IDs; listas históricas incompletas não comprovam entrada de reservas, e gols sofridos por goleiro exigem atribuição registrada. Ver decisões operacionais e API na dev.08 do README. Caixa é apenas dado manual, sem motor econômico.

Links para página de retrospecto compartilhada por par de clubes. Identidade canônica do par, sem duplicação de páginas/dados. Mostrar jogos, vitórias de cada clube, empates, gols por lado, histórico cronológico, últimos cinco. Propostas adicionais: filtros por temporada, competição e mando, maiores vitórias, aproveitamento e invencibilidade. Estatísticas devem derivar da mesma fonte de resultados e se atualizar após correções. Partidas sem resultado não contam.

## 7. UX e persistência

Manter visual escuro verde, menu recolhível, editor legível, tabelas com cabeçalhos e tratamento de tabelas largas; não sacrificar a mesa horizontal. Páginas novas podem rolar normalmente. Não criar links ou botões inertes para funcionalidades futuras. Dados novos devem integrar backups JSON/SQLite desde o primeiro commit que os persiste. Compatibilidade com backups v0.9: novas entidades inicialmente vazias; nenhum resultado inventado ou associação automática por texto. Importações parciais validam referências; preview sem alterações; merge idempotente; replace com backup/confirm; rollback integral em erro. Exportação esportiva pública não contém estado secreto da partida.

**Complemento do Commit 10 (solicitação expressa):** a página de uma competição lista suas edições, sem renderizar a classificação ou confrontos de todas elas; o usuário seleciona uma edição para abrir página própria. Links institucionais podem apontar diretamente à edição identificada. A lista é ordenada por temporada (ordem natural decrescente do texto), sem declarar uma edição atual por inferência. Sem alteração de regras ou persistência.
