# Como contribuir com o OmegaRadar

Obrigado pelo interesse em contribuir com o OmegaRadar, um projeto da [OmegaSoftwareBr](https://omegasoftwarebr.github.io/).

O objetivo é manter uma ferramenta gratuita, simples, confiável e em português brasileiro para acompanhar lançamentos de filmes e séries, com prioridade para o Brasil.

## 1. Formas de contribuir

- Reportar erros de funcionamento, datas incorretas, informações desatualizadas ou títulos duplicados.
- Sugerir melhorias de acessibilidade, desempenho e experiência de uso.
- Aprimorar os coletores, a normalização, a tradução e a deduplicação de registros.
- Sugerir novas fontes confiáveis, com documentação de acesso e licenciamento.
- Corrigir documentação e adicionar testes.

Não é necessário conhecer programação para reportar um problema ou sugerir uma melhoria.

## 2. Reportar problemas

Abra uma [issue no GitHub](https://github.com/OmegaRadar/omegaradar.github.io/issues). Antes de criar uma nova issue, verifique se já existe outra sobre o mesmo assunto.

Para problemas no site, informe:

- O que aconteceu e o comportamento esperado.
- Passos para reproduzir o problema.
- Navegador, dispositivo e sistema operacional, quando relevante.
- Captura de tela, se ajudar a demonstrar o problema.

Para correções de dados, inclua, sempre que possível:

- Nome original e nome em português da obra.
- Filme ou série; temporada e episódio, se aplicável.
- Informação atualmente exibida e a correção proposta.
- País ou região do lançamento, modalidade e plataforma.
- Link da fonte verificável e data em que ela foi consultada.

Evite incluir dados pessoais, credenciais, cookies ou tokens em issues e capturas de tela.

## 3. Preparar o ambiente de desenvolvimento

1. Faça um fork do [repositório](https://github.com/OmegaRadar/omegaradar.github.io).
2. Clone seu fork e acesse a pasta.
3. Instale Python 3.11 ou superior e Node.js, caso ainda não estejam instalados.
4. Instale as dependências do coletor:

```bash
python -m pip install -r requirements.txt
```

Crie uma branch descritiva para sua alteração:

```bash
git switch -c melhoria/nome-da-alteracao
```

Para visualizar o site utilizando seus arquivos JSON locais:

```bash
python -m http.server 8000 --directory site
```

Abra [http://localhost:8000](http://localhost:8000).

O token do TMDB é opcional e só é necessário para coletar dados dessa fonte. Para testes que não exigem acesso externo, utilize dados simulados ou arquivos locais em vez de chamadas reais.

## 4. Diretrizes de código e interface

- Mantenha o código simples, legível e coerente com a estrutura existente.
- Evite dependências desnecessárias. A interface utiliza HTML, CSS e JavaScript puros.
- Use português brasileiro em textos voltados ao público.
- Preserve a identidade visual do projeto: preto, vermelho e prata.
- Garanta boa visualização em celulares e navegação por teclado, incluindo rótulos acessíveis.
- Não remova os créditos e avisos exigidos pelas fontes.
- Não altere funcionalidades, dados ou arquivos fora do escopo da contribuição.
- Para mudanças no workflow, preserve a atualização programada, a publicação do GitHub Pages e a segurança dos secrets.

## 5. Boas práticas para fontes e informações

A precisão das informações é mais importante do que a quantidade de registros.

### Datas, horários e classificação

- Uma data **confirmada** exige uma fonte oficial verificável, como a plataforma distribuidora, emissora ou responsável pelo lançamento.
- Uma data informada somente por agregadores ou anúncios ainda sujeitos a revisão deve ser tratada como **prevista**.
- Quando não houver data ou informação suficiente, mantenha o campo como **Por definir**.
- Quando a fonte fornecer somente mês ou ano, preserve a precisão aproximada em vez de inventar um dia exato.
- Não associe um lançamento internacional ao Brasil sem indicação explícita.
- Converta horários para Brasília somente quando o instante de lançamento e o fuso de origem forem conhecidos.
- Não confunda a data de publicação de uma notícia com a data de estreia de uma obra.
- Não trate aluguel ou compra digital automaticamente como estreia em streaming por assinatura.
- Não use a disponibilidade atual de uma plataforma como prova da data de lançamento futuro.

Ao adicionar um anúncio oficial complementar em `site/data/announcements.json`, siga a estrutura de [docs/announcement-example.json](docs/announcement-example.json). O exemplo é fictício e não deve ser publicado como registro real. Utilize fontes verificáveis, região, precisão, situação e identificadores da obra quando disponíveis.

Os valores de situação utilizados no JSON são `confirmada`, `prevista` e `por_definir`. Para datas aproximadas, o campo `precision` aceita `month` ou `year`, com situação `prevista`; uma data exata utiliza `day`. A data âncora de mês ou ano não deve ser exibida como dia exato.

### Integração de novas fontes

Antes de implementar um novo coletor, considere:

1. A confiabilidade, cobertura regional e relevância da fonte.
2. A disponibilidade de API oficial ou feed RSS, preferindo esses mecanismos sempre que possível.
3. Os termos de uso, licenças, atribuições e regras de acesso.
4. Limites de requisições, cache e tratamento de falhas.
5. A identificação segura de títulos, datas, regiões e alterações.

A extração de páginas deve limitar-se às informações permitidas, respeitando robots.txt, limites de acesso e eventuais restrições. Não contorne autenticação, paywalls, bloqueios, CAPTCHAs ou mecanismos de proteção.

Utilize apenas fatos necessários à consulta de estreias, vinculando-os às fontes. Não reproduza artigos, imagens de notícias ou conteúdo protegido sem autorização.

Mantenha as bases de origem separadas e preserve os dados anteriores quando a fonte estiver indisponível. Adicione testes que cubram formatos diferentes, ausência de informação e casos ambíguos.

## 6. Execute os testes

Antes de enviar sua contribuição, execute na raiz do projeto:

```bash
python -m unittest discover -s tests -v
node tests/test_ui_logic.cjs
python scripts/validate.py
```

Os testes verificam aspectos da coleta, datas, fontes web e lógica da interface. Inclua testes para corrigir bugs ou adicionar comportamentos.

Se modificar a interface, também verifique manualmente:

- Pesquisa e filtros.
- Visualizações de cartões, agenda e alterações.
- Detalhes de filmes e séries e favoritos.
- Cabeçalho, rodapé, links de projetos e redes sociais.
- Layout em telas grandes e pequenas.

Não envie mudanças de cache local, credenciais ou dados coletados automaticamente que não façam parte da correção. Se a alteração envolver `site/data/announcements.json`, inclua somente os registros necessários e suas fontes.

## 7. Enviar as alterações

1. Revise as alterações com `git diff` e `git status`.
2. Faça commits pequenos, com mensagens claras.
3. Envie sua branch ao seu fork.
4. Abra um Pull Request direcionado à branch `main` do repositório original.

No Pull Request, descreva:

- O problema ou melhoria.
- O que foi alterado.
- Como testar.
- A issue relacionada, se houver.
- Capturas de tela para mudanças visuais e fontes verificáveis para correções de dados.

A manutenção do projeto poderá solicitar ajustes antes da integração. Mantenha a discussão respeitosa e objetiva.

## 8. Segurança e privacidade

Nunca coloque o valor de `TMDB_READ_TOKEN` ou qualquer outra credencial em arquivos do repositório, código JavaScript, dados JSON, logs, commits e Pull Requests. Utilize secrets do GitHub Actions ou variáveis de ambiente locais.

O site utiliza Cloudflare Web Analytics e armazena favoritos localmente no navegador. Evite introduzir mecanismos de coleta de dados pessoais sem necessidade e sem discussão prévia.

Se identificar uma vulnerabilidade que possa expor credenciais ou comprometer o projeto, não publique os detalhes exploráveis em uma issue pública. Utilize um canal privado com o mantenedor ou o recurso de relato privado de vulnerabilidades do GitHub, se estiver disponível.

## 9. Licença e respeito à comunidade

Ao contribuir com código, certifique-se de que possui os direitos necessários para disponibilizá-lo sob a [licença MIT](LICENSE). Conteúdos e dados de terceiros conservam suas próprias licenças e atribuições.

Seja respeitoso com outros colaboradores. Críticas construtivas, correções fundamentadas e sugestões alinhadas ao objetivo do projeto são sempre bem-vindas.

Obrigado por ajudar a melhorar o **OmegaRadar**!
