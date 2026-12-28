# Guia de migração e rollback — v0.10.0-dev.10

**Estado:** candidato à release em PLAYTEST; `0.10.0` estável depende da aprovação final. Não há banco de campanha incluído. Nenhuma regra do Futebol XL posicional, gestão de 1872 ou RPG foi importada automaticamente.

## Atualizar uma instalação existente

1. Identifique o banco em uso (por padrão `data/tiki.sqlite3`; se configurado, `TIKI_DB`). Exporte backup integral JSON e SQLite no menu Importar / exportar; encerre o servidor antes de copiar o arquivo do banco. Não copie apenas o arquivo principal de um banco aberto com WAL pendente.
2. Guarde a versão anterior e uma cópia separada dos backups. Extraia a dev.10 em outra pasta. Copie o banco para `data/tiki.sqlite3` ou configure `TIKI_DB` para a **cópia**, nunca o original durante a validação.
3. Instale as dependências se necessário (`python -m pip install -r requirements.txt`) e execute `python main.py` ou o script de início apropriado. Abra `http://127.0.0.1:8000/`.
4. Confira cadastros, partidas ativas, resultados e títulos antes de continuar a campanha. Na dev.09 → dev.10 não há migração estrutural nova. Na v0.9 → dev.10 as migrações acumuladas criam entidades ausentes, preenchem defaults administrativos e derivam resultados avulsos únicos a partir de partidas concluídas existentes; não reexecutam jogos nem desgaste. Partidas ativas são retomáveis. Não inferem edições por nomes, datas ou placares. Não criam partidas ou títulos fictícios.

## Restaurar arquivos

O formato JSON atual é 10, com leitura dos esquemas 1–10 e SQLite compatíveis. Prefira backup integral: dados parciais dependem das referências existentes. Na tela Importar / exportar, valide o arquivo (prévia não altera dados), revise inserções, conflitos e resultados derivados. A mesclagem de backup idêntico não duplica; conflitos exigem resolução explícita. Substituição total exige confirmação e gera backup de segurança. Uma restauração integral antiga pode esvaziar categorias que não existiam naquele esquema. Não use dumps SQL arbitrários ou arquivos de origem não confiável.

## Inserir histórico real (não executado nesta entrega)

- Crie competição e edição na lista de temporadas; escolha participantes e grupos manualmente. Não gere confrontos automaticamente.
- Cadastre confrontos conhecidos. Use Vincular partida encerrada para associar um jogo do motor já existente, ou Registrar resultado para informação manual. Não duplique o mesmo jogo em resultado avulso e vinculado: o software não pode inferir que representam o mesmo fato. Confira mandos, ordem esportiva, placares e cartões; desconhecido não é zero.
- Adicione escalações, reservas efetivamente utilizados, gols, sanções e goleiros somente quando conhecidos. IDs distinguem homônimos; nomes livres não são associados automaticamente ao cadastro.
- Confirme campeão somente após resolver confrontos pendentes. Títulos históricos independentes podem ser cadastrados sem recriar jogos. Reabra edição antes de corrigir dados protegidos. Verifique as homes e retrospectos.
- Nenhuma importação de fatos de Englaland foi autorizada especificamente; os exemplos de migração desta release são exclusivamente sintéticos.

## Rollback

Encerre dev.10, preserve um backup da situação atual, retorne à pasta do programa anterior e restaure o backup anterior à atualização. Não sobrescreva a única cópia. A dev.09 tem o mesmo esquema 10, mas o procedimento seguro continua sendo restaurar o backup prévio. Versões anteriores podem não conhecer campos e tabelas migrados; não as execute sobre a única cópia de um banco atualizado. Dados lançados depois da migração não estarão no backup antigo; reconcilie-os explicitamente, sem reimportar indiscriminadamente.

## Limitações mantidas

- Competições modeladas como pontos corridos, confrontos escolhidos manualmente, sem chaveamento automático, promoção/rebaixamento, economia automática ou disciplina entre jogos. Caixa é um registro manual, não um motor econômico. Não há implementação das fórmulas de gestão 1872 neste ciclo.
- Dados históricos incompletos continuam sinalizados: cronologia, cartões, escalações, reservas utilizados, gols sofridos e nomes livres. Não se inferem dados faltantes. O placar oficial de WO conta coletivamente; pênaltis de desempate separados. Homologação tem um campeão por edição, sem diário completo de revisões.
- A ordenação da lista de edições usa o texto da temporada de forma natural decrescente; não assume uma data corrente nem um calendário universal. A página isolada evita renderizar as outras edições e consultar suas classificações, mas a interface ainda carrega o cadastro administrativo global (sem paginação/lazy loading dos dados brutos). O filtro de competição agrega as edições conforme as regras anteriores.
- O protótipo é local. Exportação administrativa contém estados completos; não confundir com súmula esportiva pública. Não é sistema multiusuário remoto com autenticação. Testes de navegador com ponte para API real e bases sintéticas não substituem playtest na máquina do usuário.

## Validação da release

Conferir lista com várias temporadas, abrir uma edição e voltar, editar/fechar/reabrir, trocar grupo sem perder pontos, registrar resultado e vincular partida, abrir homes e filtros, verificar retrospecto, restaurar backups, retomar partida ativa. Ver `VALIDACAO_DEV_10.md` e logs. Após aprovação expressa, preparar a versão estável sem incluir novos módulos neste ciclo.
