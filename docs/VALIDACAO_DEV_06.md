# Validação — v0.10.0-dev.06

**Commit 06 — feat/competition-standings** (etapa incremental, sem repositório Git). Base: ZIP exato da dev.05 aprovada. Classificação geral/por grupo, critérios por edição e sinalização de lacunas. Nenhuma regra esportiva substituída; sem Commit 07 ou automatização de confrontos.

## Testes executados

| Suíte | Base | Entrega |
|---|---:|---:|
| API original e módulos anteriores | 99 | 99 |
| Interface anterior | 15 | 15 |
| API de classificação | — | 5 |
| Interface de classificação | — | 1 |
| Total aprovado | 114 | 120 |
| Falhas finais / ignorados | 0 / 0 | 0 / 0 |

`python -m unittest discover -s tests -v`: referência 114/114 (72,666 s); regressão final 120/120 (75,031 s). Logs em `test-logs/dev06/`. Chromium/Playwright com ponte para API real (não é instalação no PC do usuário). `node --check web/app.js` e `python -m compileall -q tiki tests` aprovados. Comparação byte a byte e SHA-256 confirmou que `tiki/match_engine.py`, `tiki/editor.py`, `tiki/report.py` e `tiki/history.py` permanecem idênticos ao ZIP-base. Hash do ZIP-base em `test-logs/dev06/base-sha256.txt`.

## Critérios verificados

- Exemplo sintético A/B/C/D da especificação: A com 7 pontos, 3J, 2V, 1E, 0D, 5GP, 2GC, +3SG e V/E/V. Troca de grupo conserva ID e totais. A correção para 0–0 produz 5 pontos, 3GP, 2GC, +1SG; D também recalculado. Pontuação 2–1–0 e exclusão recalculam. Clube sem jogos incluído; nenhuma partida criada.
- Resultados de outras edições, avulsos, confrontos sem resultado/cancelados fora da tabela; WO usa placar oficial, desempate por pênaltis permanece empate. Retrospecto limitado a cinco jogos com ordem conhecida; não usa instante de inserção. Cartões conhecidos, eventos parciais, desconhecidos e zero distintos.
- Minitabela multilateral balanceada, confronto direto ausente/desbalanceado, empate sem desempate, disciplina incompleta, critérios inválidos/duplicados rejeitados. Grupos são visualizações dos mesmos totais.
- Partida efetivamente disputada: teste integrado anterior ampliado para conferir zero resultados enquanto ativa, resultado único após encerramento, preservação depois de vinculação repetida e exclusão do motor. A leitura estatística não modifica dados.
- JSON/SQLite novo, preview, merge idempotente e compatibilidade com legado. Banco sintético produzido pela dev.05 original (um resultado oficial, um jogo ativo, dois participantes e um grupo) aberto diretamente e restaurado via JSON e SQLite. Todos os registros iguais, exceto critérios padrão acrescentados; reabertura idempotente, classificação correta e comando real na partida ativa aceito nos três caminhos. Logs da migração em `migration-real-dev05.txt`.
- Navegador: classificação geral, por grupo, clube sem jogos, cartões incompletos, último resultado, mudança de pontos/critério e correção do placar após atualização.

## Ocorrências durante a validação

A primeira tentativa de teste de navegador excedeu o limite do ambiente; a seguinte revelou timeout por seletor de rótulo exato de um campo de desempate. O seletor recebeu nome acessível explícito e o teste passou (ver `new-ui-final.txt`). A primeira regressão completa (120 testes) teve uma falha no teste antigo `test_extra_time_disabled_or_regulation_winner`: o segundo jogo reaproveitava desgaste/lesões aleatórios do primeiro, mas esperava gol no primeiro chute. Apenas a preparação sintética desse teste foi tornada determinística (condições zeradas e diferença de atributos), sem alterar o motor nem retirar as asserções. Repetição isolada passou e a regressão final passou 120/120, incluindo as novas asserções de integração. Os logs iniciais foram preservados; `new-ui.txt` é a tentativa interrompida. Nenhuma alteração de código de produção após a regressão final.

## Decisões e limites do playtest

- Pontos obrigatoriamente primeiro; padrão vitórias, saldo, gols pró, confronto direto, menos amarelos, menos vermelhos. Critérios opcionais podem ser reordenados/omitidos. Nome e ID não resolvem posição esportiva. Posição compartilhada com `=` e lacuna subsequente quando empatado.
- Confronto direto: minitabela de pontos configurados, saldo e gols pró uma vez por bloco empatado, sem reaplicação em subgrupos. Exige que cada par do bloco tenha o mesmo número positivo de jogos. Critério indisponível é sinalizado e os seguintes podem desempatar.
- CA/CV: subtotal conhecido inclusive eventos individuais com total desconhecido; cobertura por tipo em jogos com total informado. Critério de cartões é ignorado no bloco se qualquer clube tem total desconhecido desse tipo. Outros critérios válidos ainda podem desempatar.
- Últimos cinco seguem convenção da chave histórica (ordem explícita, semana, data; ID só ordenação visual), com fallback de semana/data da agenda se todos os campos do resultado faltarem. Jogos inteiramente sem ordem ficam fora do retrospecto, não dos totais. Mistura de referências e ambiguidade sinalizadas. Não deduz data, gol ou cartão inexistente.
- Posições por grupo recalculadas nos respectivos blocos; agregados idênticos aos gerais. Fonte exclusiva: `results`; duplicatas manuais independentes ainda exigem reconciliação explícita, conforme dev.05. Nenhum título automático.
- Sem novas tabelas, migração acrescenta `tie_breakers` aos JSON de edições existentes; exportação esquema 8, leitura 1–7. Rollback exige cópia pré-migração. Testes não substituem playtest local.

## Checklist

Abrir edição com resultados; conferir tabela geral e grupos, inclusive sem jogos; alternar grupo; conferir pontos e saldo; mudar pontuação 3–1–0 para 2–1–0; reordenar critérios; testar empate sem confrontos suficientes e cartões desconhecidos; registrar WO e empate com pênaltis; corrigir/excluir resultado; verificar últimos cinco; disputar e encerrar confronto; restaurar backup. Aguardar aprovação antes do Commit 07 — Títulos e encerramento.
