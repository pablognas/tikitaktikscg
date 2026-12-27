> **Arquivo histórico de transição:** texto original da entrada v0.10. Para o estado após a implementação, consulte `03_ROADMAP_V0_10.md` e `../VALIDACAO_DEV_04_1.md`. A base atual para o próximo commit, após aprovação, é o ZIP da dev.04.1. O ZIP da dev.12 é mantido separadamente.

# Tiki-Taktiks Card Game — transferência de contexto v0.10

**Data:** 27/12/2026. **Objetivo:** iniciar novo chat no mesmo projeto, mantendo o desenvolvimento incremental e o código da v0.9.

## Como retomar

Anexe os cinco documentos Markdown deste pacote e o arquivo original `Tiki_Taktiks_Card_Game_v0_9_0_dev_12.zip`. Se preferir, anexe o ZIP de transferência que contém todos eles e peça ao assistente para extrair e ler os arquivos. O código-base é indispensável para implementar; os Markdown não o substituem.

| Arquivo | Finalidade |
|---|---|
| `00_LEIA_ME.md` | Instruções para retomar |
| `01_CONTEXTO_V0_9.md` | Estado técnico e esportivo verificado na base |
| `02_ESPECIFICACAO_V0_10.md` | Requisitos, invariantes e decisões propostas |
| `03_ROADMAP_V0_10.md` | Dez commits, dependências e critérios de aceitação |
| `skills/tiki-taktiks-dev/SKILL.md` | Procedimento reutilizável para implementar cada commit |

O arquivo `SKILL.md` contém instruções para leitura pelo agente; sua presença em um ZIP não significa que uma skill tenha sido instalada ou ativada automaticamente.

## Prompt inicial sugerido

> Estamos retomando o desenvolvimento do Tiki-Taktiks Card Game para a v0.10. Leia integralmente os Markdown anexados, inclusive SKILL.md, e extraia o ZIP da dev.12 que é a base real. Preserve todas as funcionalidades da v0.9. O roadmap e a arquitetura da v0.10 foram aceitos como plano; implemente exclusivamente o Commit 01 — Cadastro de competições, sem antecipar os demais. Confirme a versão do código, execute os testes de referência, implemente, teste, documente e entregue o ZIP completo v0.10.0-dev.01 para meu playtest. Não avance até minha aprovação. Distinga regras existentes, requisitos expressos e propostas técnicas. Não gere confrontos automaticamente em hipótese alguma.

## Estado de aprovação

- v0.9: commits 01–11 aprovados (o 10 foi corrigido pela dev.10.1). O 12 foi entregue e a conversa avançou para o planejamento de competições; o usuário aceitou o roadmap da v0.10 e pediu a transferência de contexto. Não houve uma entrega separada denominada v0.9.0 final nem aprovação específica de todos os cenários da disputa de pênaltis.
- Base exata: `Tiki_Taktiks_Card_Game_v0_9_0_dev_12.zip` (versão interna `0.9.0-dev.12`). SHA-256: `7ae143a7493cbc146aef99135c4a505e9923c5a104993e2366050fee7a1cafa6`.
- v0.10: roadmap aceito como plano; **0 de 10 commits implementados**. Nenhum código foi alterado na preparação deste pacote.
- Os números de testes citados são os resultados reportados na entrega anterior e a inspeção do código confirma 69 métodos de teste da API; não houve nova execução da suíte neste handoff.

## Hierarquia de fontes

1. Instruções expressas mais recentes do usuário sobre esta variante e esta issue.
2. Código e documentação da versão-base, como referência de comportamento implementado, e documentos consolidados pertinentes ao subsistema.
3. Propostas deste pacote: não são regras consolidadas; implementar no escopo previsto e declarar as interpretações operacionais.
4. Conversas antigas: histórico, não autoridade para reintroduzir regras superadas.

O Card Game é uma variante em teste. Não confundir com Futebol XL posicional, RPG de futebol ou a gestão completa de 1872. O cenário de Englaland é playtest. O módulo v0.10 de pontos corridos não revoga regulamentos históricos de copas ou regras de outros modos.
