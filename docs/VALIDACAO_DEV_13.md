# Validação — v0.10.0-dev.13

Etapa incremental `feat/coach-home-and-player`, sobre o ZIP exato dev.12. Não é commit Git. PLAYTEST: extensão da elegibilidade para treinador-jogador solicitada pelo usuário; nenhuma alteração do motor, economia, tática, moral ou resolução de pênaltis.

| Suíte | Referência dev.12 | Dev.13 |
|---|---:|---:|
| API | 128 | 132 |
| Interface | 22 | 23 |
| Total | 150 | 155 |
| Falhas finais | 0 | 0 |
| Ignorados | 0 | 0 |

Execução de `python -m unittest discover -s tests -v` em árvores isoladas, bancos temporários. Logs integrais `docs/test-logs/dev13/baseline.log` e `regression.log`. Quatro novos testes API: home/filtro de nacionalidade; identidade, invariantes e ciclo de vida; partida real e histórico; escalação, rascunho, round-trip e rollback de backups inválidos. Novo teste Chromium/Playwright, ponte TestClient à API real: filtro, home, habilitação, condição física, escalação padrão e desativação. Todos os testes anteriores preservados. Após a regressão foram ajustados dois textos da interface: a ficha sem clube é rotulada como treinador, não agente livre, e o aviso de disputa de pênaltis obrigatória foi explicitado. Os testes de navegador específicos de treinador e filtro de jogadores passaram novamente (`new-ui-final.log`, `origins-ui-final.log`). `node --check web/app.js` e `python -m compileall -q tiki tests` passaram. Não testado no computador ou banco real do usuário.

## Compatibilidade e integridade

- `compatibility-dev12.py`: base sintética do código original dev.12, incluindo treinador existente, perfis, origens, título, resultado manual, partida concluída e partida ativa. Abertura direta, importação JSON e SQLite, prévia sem escrita, merge idempotente, reabertura e retomada de comando real passaram; dados idênticos antes do comando. Treinador legado permanece sem ficha habilitada. Log `compat.log`.
- `active-coach-backup.py`: partida real em andamento com treinador-jogador selecionado no duelo. Importação JSON e SQLite preserva a ficha, o snapshot e a perspectiva; comando retomado. Log `active-coach.log`.
- As verificações dos scripts de compatibilidade são adicionais à contagem 155. Backups sintéticos não incluídos.
- `hashes.txt`: `match_engine.py`, `report.py`, `history.py`, `statistics.py`, `competitions.py`, `honours.py`, `head_to_head.py`, `store.py` integralmente idênticos à base. Edição, perfis, API e validação de importação receberam extensão; data_export alterado apenas para a versão. Nenhuma tabela/campo novo; schema 11, leitura 1–11. A ficha usa ID reservado `coach:<cid>` no cadastro existente de jogadores; validação dos vínculos em abertura/importação. Versões anteriores desconhecem essa semântica: restaurar cópia pré-dev.13 para rollback.

## Decisões e limitações

A home exibe informações atuais do treinador e carreira **como atleta**; não existem snapshots de treinador responsável por partida, portanto não se inferem vitórias, derrotas ou títulos como técnico. Nacionalidades usam comparação NFC, caixa e espaços externos ignorados, sem equivalências de idioma. Treinador vinculado a clube pode habilitar ficha, escolher posição (padrão MEI), definir condição física, escalar como qualquer outro atleta. DEF/CTRL/ATK/OVR fixos 0; mapas de cobrança/defesa null, sem carta impressa e contrato de jogador. Redutores de posição e condição física existentes se aplicam. Ausência de mapa bloqueia a resolução de cobrança pelo treinador ou contra treinador no gol, e pode impedir completar disputa se ele for cobrador obrigatório. Não se presumiu erro/gol automático nem isenção de ciclo. Ficha vinculada não é agente livre negociável; mudança de clube pelo treinador registra movimentação administrativa, sem taxa, ajusta escalação e rascunhos, preserva condição. Se desligado do clube, ficha fica indisponível para escalação. Desativação/exclusão remove ficha ativa e corrige escalações, preserva histórico, reativação reutiliza ID e pede nova condição. Travas de partida ativa impedem alterações de treinador com ficha vinculada. Exportações parciais de jogadores vinculados exigem treinador correspondente no destino. Sem automação econômica ou efeitos de moral/formação. Nenhuma regra consolidada substituída. Aguardar aprovação.
