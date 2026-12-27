---
name: tiki-taktiks-dev
description: Desenvolver o Tiki-Taktiks Card Game local de forma incremental, preservando regras, dados, API e interface. Usar para implementar, corrigir, testar ou revisar um commit da v0.10 de competições e história esportiva.
---

# Skill — desenvolvimento incremental Tiki-Taktiks

## Quando usar

Quando o usuário solicitar um commit do roadmap, aprovar uma entrega e pedir a próxima, reprovar uma funcionalidade, ou pedir correção/revisão do sistema. Esta é uma instrução de trabalho para o agente, não um plugin instalado nem uma extensão executável. Usar junto a `01_CONTEXTO_V0_9.md`, `02_ESPECIFICACAO_V0_10.md` e `03_ROADMAP_V0_10.md` (raiz do pacote).

## Princípios obrigatórios

- Trabalhar sobre o ZIP/código exato da última versão aprovada; para o primeiro commit, dev.12. Verificar a existência dos arquivos, extrair para diretório novo, ler README/CHANGELOG e inspecionar código real. Nunca reconstruir o motor por memória, nem afirmar que editou arquivo indisponível.
- Uma funcionalidade/commit por entrega. Não antecipar grupos, confrontos, classificação ou páginas futuras; alterar apenas dependências estritamente necessárias. Não prosseguir após reprovação até corrigir e receber aprovação. Não gerar confrontos automaticamente em nenhuma circunstância.
- Distinguir REGRA CONSOLIDADA (documento pertinente), REGRA EM TESTE (Card Game), IDEIA (proposta não aprovada), PLAYTEST (cenário). Diante de alteração esportiva, descrever regra atual, mudança, subsistemas afetados e se substitui/complementa. Não importar regras do Futebol XL posicional, RPG ou gestão 1872 sem decisão expressa.
- Usuário prefere implementação real e testável, não apenas roadmap quando pede para executar. Não alegar trabalho em segundo plano. Não inventar contagens de testes, screenshots, links, arquivos, aprovações ou commits Git. Se não houver repositório Git, usar o termo commit como etapa incremental; só fornecer hash Git se realmente criado.

## Fluxo por commit

1. Identificar commit seguinte pelo roadmap e aprovação explícita. Registrar versão anterior e escopo, status e critérios de aceitação. Comunicar plano breve. Extrair ZIP original em pasta isolada. Se não existir, tentar recuperar arquivo anexado; se não for possível, declarar bloqueio e pedir o pacote, não inventar implementação.
2. Inspecionar código, modelos, banco, rotas, funções do frontend, imports/exports e testes afetados. Conferir regras vigentes. Executar baseline em banco temporário; registrar falhas preexistentes. Se necessário, executar navegador separadamente. Não mexer no banco real do usuário.
3. Implementar mudança mínima com arquitetura existente. API global coordena transações e chamadas; novos módulos não duplicam lógica do motor; `match_engine.py` não acessa SQLite. Usar IDs estáveis, validação estrita (não aceitar booleanos como números), `RuleError`/`require`, consultas parametrizadas, FKs e unicidade. Não editar estado secreto da partida no frontend.
4. Se houver persistência nova, atualizar **no mesmo commit**: migração idempotente em `store.py`, exportação JSON e SQLite, importação/validação/ordem de dependências, endpoints e tela de importação/exportação, compatibilidade com backups antigos, testes. Não depender de migração futura para evitar perda de dados.
5. Acrescentar testes unitários/integrados específicos. Verificar negativos, duplicidade, rollback, isolamento, persistência e atualização da UI. Rodar regressão; comparar arquivos que não deveriam mudar com base (hash/diff). Em UI, preservar menu, mesa horizontal, privacidade, acessibilidade, seleção, tokens e mapas; não criar controles falsos.
6. Atualizar versão em API, `api-info`, exportação, cabeçalho/UI, README e CHANGELOG conforme lugares reais encontrados. Documentar novos endpoints, campos, migração, uso e limitações. Incluir dados sintéticos só nos testes/exemplos, nunca banco de produção. Atualizar status do roadmap (implementado, aguardando aprovação). Se decisão nova não explicitada pelo usuário, declarar interpretação e como validar.
7. Empacotar ZIP completo, mantendo raiz `tiki_taktiks_api/`, com código, requirements, scripts de início, README/CHANGELOG, testes e exemplos pertinentes. Excluir `.venv`, `__pycache__`, caches, arquivos temporários, bancos da campanha e credenciais. Verificar lista/CRC do ZIP, presença de arquivos e versão. Oferecer links reais do sandbox; se gerar captura, confirmar arquivo e descrever cenário realmente testado. Não fornecer links a arquivos não verificados.
8. Entregar resultado com versão, descrição curta do comportamento, testes aprovados/falhos/ignorados e limitações, migração/rollback, checklist de playtest, progresso e próximo commit. Aguardar aprovação antes de continuar.

## Testes e segurança dos dados

A referência dev.12 reportou 69 testes API e 9 de interface. Confirmar com execução nova; não tratar número histórico como aprovação atual.

```bash
python -m unittest discover -s tests -p 'test_api.py' -v
node --check web/app.js
python -m unittest discover -s tests -p 'test_lineup_ui.py' -v
# Repetir individualmente para os demais test_*_ui.py
```

Playwright/Chromium opcionais; usar `TIKI_CHROMIUM` se necessário. Reaproveitar padrões dos testes existentes (FastAPI TestClient e ponte para fetch do navegador quando HTTP direto não funciona). Não usar ponte simulada como prova de instalação no PC do usuário. Se suíte conjunta travar, separar execuções e reportar o que de fato concluiu. Testes novos podem ficar em `tests/test_competitions*.py`; não esquecer de incluí-los no comando de regressão.

Para migrações, testar banco antigo com registros e partidas em andamento, abrir duas vezes, JSON/SQLite novo e antigo, exportar/restaurar e comparar dados, preview não altera, merge idêntico não duplica, conflito aborta, replace requer confirmação e backup, rejeitar referências órfãs e escopos inválidos. Não executar SQL de banco recebido. Não degradar esquema antigo silenciosamente. Explicar que voltar à versão anterior pode exigir restauração do backup pré-migração. Não divulgar dados administrativos secretos em súmulas esportivas.

## Invariantes do módulo v0.10

- Participação pertence a (edição, clube); grupo é só classificação visual; trocar grupo nunca recria participação ou reinicia pontos.
- Confrontos escolhidos pelo usuário, inclusive intergrupos; nenhum gerador automático, nem implicitamente ao criar edição/grupo/participante.
- Um resultado oficial por confronto e uma associação por partida jogada. Histórico e tabela derivam de fonte única; não duplicar placar/estatísticas nem por reimportação.
- Somente partidas válidas concluídas contam; placar oficial para WO; desempate por pênaltis separado; cartões desconhecidos não são zero. Ordenação dos últimos cinco usa cronologia esportiva.
- Registro manual não altera condições de jogadores. Transferência/exclusão de atleta não altera súmula ou história. Correção/exclusão de resultado atualiza agregados. Títulos só com confirmação explícita.
- Não inventar dados históricos de Englaland. Não automatizar finanças, federação, chaves eliminatórias, disciplina interpartidas ou regras de promoção/rebaixamento nesta issue.

## Convenção de versões e resposta

`Tiki_Taktiks_Card_Game_v0_10_0_dev_01.zip` ... `dev_10.zip`; correções `dev_XX_1.zip` se necessário. Versão interna `0.10.0-dev.XX` ou `0.10.0-dev.XX.1`; release `0.10.0` somente após aprovação final. Nome de ramo/commit sugerido no roadmap; não afirmar uso de Git se não houver execução real.

Resposta em português: título do commit + link ZIP + mudanças específicas + decisões/limitações + validação verificável + instruções de atualização + breve checklist + próximo commit. Preferir resumo útil a repetir todo o roadmap. Não prometer entrega posterior nem pedir confirmação desnecessária quando o escopo já está aprovado. Em caso de lacuna esportiva, marcar proposta operacional, respeitar a especificação e limitar o impacto. Nenhuma regra consolidada é alterada pelo simples sucesso de um teste.
