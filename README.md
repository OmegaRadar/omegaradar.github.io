# Ω OmegaRadar v1.1

**OmegaRadar — Estreias de filmes e séries** é um projeto da [OmegaSoftwareBr](https://omegasoftwarebr.github.io/), desenvolvido para GitHub Pages, com visual preto, vermelho e prata, sem login para os visitantes.

## O que o site apresenta

- Filmes e séries em um catálogo pesquisável, com busca tolerante a pequenos erros de digitação.
- Estreias em cinema, digital e streaming; consulta por plataforma, região, situação e período.
- Agenda de episódios: temporada, total anunciado, número, título, data, horário e duração.
- Horário de Brasília quando existe um instante publicado na fonte. Sem horário, mostra **Por definir**.
- Datas brasileiras têm prioridade. Datas globais ou estrangeiras são sinalizadas separadamente.
- Dados faltantes: **Por definir**. Datas aproximadas (mês ou ano) não são apresentadas como dias exatos.
- Sinopse curta, capa e link de trailer quando encontrados; sem notícias, críticas ou player de filmes.
- Favoritos locais no navegador, cards, agenda e alterações de datas/horários conhecidas.
- Interface responsiva; manifesto e cache offline básico para instalação onde o navegador suportar PWA.

## Instalação no GitHub Pages

### 1. Repositório

Crie um repositório **público**, com branch padrão `main`. Se desejar o domínio personalizado gratuito, crie um repositório de usuário/organização com nome `<usuario-ou-organizacao>.github.io` (por exemplo, uma organização `omegaradar`, se o nome estiver disponível). Caso contrário, utilize o seu repositório comum `OmegaRadar` e o endereço será `https://<usuario>.github.io/OmegaRadar/`.

Extraia o ZIP e suba **todo o conteúdo** da pasta do projeto para a raiz do repositório, inclusive a pasta oculta `.github`. Não suba apenas a pasta `site`.

### 2. Configurar TMDB (gratuito para uso não comercial, sujeito aos termos)

O TVmaze, os feeds RSS, a Wikipédia e o Wikidata funcionam sem chave. O TMDB é **opcional** para ampliar o catálogo de filmes e séries, obter metadados em português, capas, trailers e disponibilidade brasileira via JustWatch. Sua ausência não impede a atualização das outras fontes.

1. Acesse [TMDB](https://www.themoviedb.org/) e crie/acesse a conta do responsável pelo projeto.
2. Em [Configurações da API](https://www.themoviedb.org/settings/api), solicite acesso de desenvolvedor e copie o **API Read Access Token** (não a chave curta v3).
3. No GitHub, abra **Settings → Secrets and variables → Actions → New repository secret**.
4. Nome: `TMDB_READ_TOKEN`. Valor: o token de leitura copiado do TMDB.
5. Salve. O token nunca deve ser colocado em JavaScript, README ou arquivo JSON público.

A configuração é feita uma única vez pelo administrador; não há login ou chave para o público.

### 3. Publicar — configuração obrigatória, mesmo sem token TMDB

**Erro `Get Pages site failed / Not Found`:** não é problema do TMDB. Antes de executar o workflow, ative o Pages em [Settings → Pages do repositório atual](https://github.com/OmegaRadar/OmegaRadar/settings/pages). Em Build and deployment, selecione **GitHub Actions** como Source. O workflow v1.1 verifica a configuração logo no início, evitando gastar minutos coletando e traduzindo sem poder publicar. O token automático do GitHub Actions não tem permissão administrativa para ativar Pages do zero; não criamos um PAT extra. Basta essa configuração inicial na interface.

1. Em **Settings → Pages**, selecione **Source: GitHub Actions**.
2. Abra **Actions → Atualizar e publicar OmegaRadar → Run workflow** (na branch padrão `main`).
3. Aguarde coleta, testes, tradução, armazenamento do JSON e publicação.
4. O endereço do site aparece no deploy em **Settings → Pages**.

Se o push de dados falhar por permissões, verifique **Settings → Actions → General → Workflow permissions** e a proteção da branch; o workflow necessita autorização para gravar apenas os JSONs.
A publicação usa os próprios artefatos do Pages, portanto não depende de um novo workflow disparado por um commit do bot.

### 4. Atualização a cada seis horas

O cron executa às **03:17, 09:17, 15:17 e 21:17**, horário de Brasília (00:17, 06:17, 12:17 e 18:17 UTC). O GitHub pode atrasar execuções programadas. Repositórios públicos inativos por 60 dias podem ter o cron desabilitado pelo GitHub; reative em Actions se necessário.

O bot consulta as APIs, preserva o último feed válido se uma fonte falhar, guarda até 30 dias de alterações identificadas, grava JSONs no repositório e publica o Pages. O horário da última coleta bem-sucedida fica visível no site.

## Fontes e alcance da versão 1.1

| Fonte | Como é utilizada |
|---|---|
| [TVmaze](https://www.tvmaze.com/api) | Agenda global e brasileira, episódios, duração, horário de estreia na origem e plataforma de exibição. O endpoint completo é armazenado pela fonte por 24h; agendas diárias e detalhes complementam as datas próximas. |
| [TMDB](https://developer.themoviedb.org/) | Datas regionalizadas de cinema/digital, dados localizados, séries, temporadas, trailers e imagens. Datas de TV sem país explícito ficam internacionais/não confirmadas no Brasil. |
| [JustWatch via TMDB](https://developer.themoviedb.org/reference/movie-watch-providers) | Disponibilidade atual no Brasil (assinatura, grátis, anúncios, aluguel e compra), não necessariamente a data futura de estreia. |
| [Cinema e Afins](https://cinemaeafins.com.br/feed/) | Feed público RSS em português: fichas de filmes e anúncios de temporadas/streaming com datas explícitas, total de episódios e duração quando inequívocos. |
| [JBox](https://www.jbox.com.br/feed/) | Feed RSS de cinema/anime: datas brasileiras, plataformas e outros mercados quando indicados. |
| [Anime News Network](https://www.animenewsnetwork.com/news/rss.xml) | Feed RSS em inglês: estreias de anime/TV com datas identificáveis; região não inferida. |
| [Anime UK News](https://animeuknews.net/feed/) | Feed RSS em inglês: estreias cinematográficas explícitas no Reino Unido. |
| [Wikipédia](https://en.wikipedia.org/wiki/List_of_American_films_of_2027) | Extração de tabelas abertas de calendário de filmes americanos no ano corrente e nos anos que cobrem a janela. Datas internacionais/não regionalizadas e modalidade por definir quando não especificada. |
| [Wikidata](https://www.wikidata.org/) | API pública gratuita, em lotes, para enriquecer os filmes extraídos com identificadores IMDb, títulos em português e datas de lançamento com qualificadores regionais e precisão. |
| Anúncios complementares | Arquivo `site/data/announcements.json` para registros oficiais específicos; dados existentes são preservados na atualização. |

As datas fornecidas por agregadores são tratadas como **previstas**, pois não são uma garantia oficial e podem ser alteradas. A situação **confirmada** é reservada a um anúncio oficial registrado com a fonte. **Internacional/global** é uma região, não um grau de certeza. Uma data global não comprova automaticamente disponibilidade no Brasil.

A API TMDB distingue **cinema**, **digital** e **TV**. Digital pode ser aluguel ou compra, não streaming por assinatura. Por isso, não inferimos uma data futura de streaming só pela data digital ou pela presença da plataforma no catálogo atual.

Esta versão inclui as novas fontes já coletadas ao vivo. O catálogo TVmaze original foi obtido da versão atual do seu repositório, sem apagar dados existentes. As quatro referências iniciais de cinema, se ainda válidas, continuam como consulta manual temporária. O TMDB pode ser ativado posteriormente.

A coleta de RSS extrai apenas fatos de estreias em estruturas e frases reconhecíveis; não replica notícias, sinopses de matérias ou suas imagens. Se a notícia não traz data identificável, não é transformada artificialmente em estreia. Quando falta o ano e o anúncio permite uma estimativa próxima, o registro fica previsto, com aviso de ano estimado. Feeds rotativos preservam anúncios anteriores conhecidos enquanto estiverem na janela, e uma nova observação da mesma obra substitui o registro da fonte; artigos já fora do feed não são monitorados permanentemente. As fontes foram testadas ao vivo. O scraper usa tabelas abertas da Wikipédia, identifica o bot e verifica robots.txt. Ele não contorna bloqueios, não consulta páginas privadas, não copia artigos, nem faz raspagem genérica da Internet. Datas de agregadores, Wikidata, Wikipédia e RSS ficam previstas; confirmação depende de fonte oficial verificável.

As consultas das APIs são limitadas a **1 requisição por segundo ao TVmaze**, **5 por segundo ao TMDB**, e por padrão 1 por segundo a cada domínio web. O cliente usa cache HTTP condicional (ETag e Last-Modified), espera o intervalo Retry-After quando solicitado e mantém o último feed válido em caso de falha. O cache fica fora do site publicado. Os visitantes consultam somente os JSONs estáticos; não há cota cobrada por pesquisa do visitante.

A cobertura é limitada à janela configurada e às informações conhecidas pelas fontes. Não há garantia de que todos os filmes, séries, países ou streamings estejam disponíveis, especialmente anúncios ainda não registrados nas APIs.

### Tradução

A API TMDB é consultada com `language=pt-BR`, usando sinopse oficialmente localizada quando existe. O workflow também tenta tradução automática local com Argos Translate, inicialmente para inglês, espanhol, francês, alemão e italiano. Modelos ausentes não impedem a coleta. A tradução automática é identificada e o título original de episódio é preservado. Não traduzimos automaticamente nomes oficiais de obras, que podem ser marcas/títulos próprios. Textos não identificados, títulos de outras línguas ou modelos indisponíveis mantêm o título da fonte ou “Por definir” na sinopse.

Para configurar idiomas em **Settings → Secrets and variables → Actions → Variables**, crie `RADAR_LANGUAGES`, por exemplo `en,es,fr,de,it,ja,ko,zh`. A disponibilidade depende do catálogo de modelos Argos; há traduções via inglês e os modelos adicionais aumentam o tempo e tamanho do cache. Para desativar tradução local, defina `RADAR_TRANSLATE` como `false`.

### Ajustes

Edite `config.json`:
- `past_days`: janela de datas anteriores (a agenda diária TVmaze complementa até sete dias recentes).
- `future_days`: janela de acompanhamento futuro; padrão 180 dias.
- `tvmaze_max_shows`: máximo de séries da descoberta (prioriza BR e streaming global).
- `tmdb_pages_per_query`: páginas por consulta de descoberta; aumentar melhora a cobertura, mas aumenta o volume de chamadas.
- `watchlist_movies`, `watchlist_series` e `watchlist_tvmaze`: IDs numéricos das respectivas fontes para consultar títulos específicos, inclusive sem data publicada.

Os limites evitam consultas excessivas e mantêm o catálogo leve. A pesquisa do visitante opera sobre o catálogo coletado, não é uma consulta ilimitada em tempo real à internet. Fontes RSS e páginas adicionais exigem adaptadores para validar fatos e respeitar as regras da origem. A opção `wikidata_enrichment` permite desativar o enriquecimento auxiliar se necessário.

### Anúncios oficiais / datas aproximadas

O arquivo `site/data/announcements.json` usa o mesmo formato de dados dos coletores. Adicione um título ou complete um registro com IMDb conhecido, que permite unificação exata com as outras fontes. A situação confirmada deve usar uma fonte primária verificável (distribuidora/streaming). Nunca marque uma previsão como confirmada. Use:
- `date: "2027-03-01", precision: "month", status: "prevista"` para “março de 2027 (aprox.)”;
- `date: "2027-01-01", precision: "year", status: "prevista"` para “2027 (aprox.)”;
- `date: null, status: "por_definir"` quando a data não foi divulgada.

O dia 01 serve somente como âncora técnica e não aparece como dia de estreia nas datas aproximadas. Veja `docs/announcement-example.json` (estrutura fictícia, não publicada). Altere o arquivo quando a fonte oficial mudar e registre nova data de consulta em `updated_at`. Para que um anúncio oficial antigo não permaneça indefinidamente, indique `expires_at` quando apropriado.

## Atualizar instalação existente da v1.0

Envie todos os arquivos do pacote de atualização v1.1 para os caminhos correspondentes na raiz do repositório, substituindo os arquivos de mesmo nome, de preferência no mesmo commit. O pacote de atualização não contém `site/data/tvmaze.json`, `site/data/tmdb.json`, `site/data/announcements.json` nem `site/data/status.json`, para evitar substituir dados coletados e configurações manuais. Depois de habilitar o Pages, use Actions → Atualizar e publicar OmegaRadar → Run workflow. Se fizer uploads em vários commits, execute novamente após concluir todos os uploads. Não remova os arquivos existentes que não vierem na atualização.

## Desenvolvimento local

Não é necessário instalar Node.js para executar o site; ele é HTML/CSS/JS puro. Instale Python 3.11 ou superior para o coletor.

```bash
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v
node tests/test_ui_logic.cjs
python scripts/validate.py
python -m http.server 8000 --directory site
```

Abra `http://localhost:8000`. Não abra o HTML diretamente com duplo clique: o navegador pode bloquear a leitura dos arquivos JSON por segurança. Para coletar localmente:

```bash
python scripts/update.py --source tvmaze
# Configure TMDB_READ_TOKEN no ambiente, se desejar consultar TMDB.
python scripts/update.py --source tmdb
# Novas fontes sem chave, para testes individuais:
python scripts/update.py --source wikipedia
python scripts/update.py --source rss_cinema
python scripts/update.py --source rss_jbox
python scripts/update.py --source rss_ann
python scripts/update.py --source rss_animeuk
```

## Estrutura

```
.github/workflows/radar.yml   Atualização e publicação programadas
config.json                  Limites e listas de acompanhamento
scripts/update.py            Coleta e normalização
scripts/http_client.py       Limites, cache condicional e espera de segurança
scripts/web_sources.py       RSS, extração de tabelas e API Wikidata
requirements.txt             Dependência do coletor HTML
scripts/translate.py         Tradução local opcional
scripts/validate.py          Validação pré-publicação
tests/                       Testes do coletor e lógica do site
site/index.html              Interface do radar
site/style.css               Identidade visual e responsividade
site/app.js                  Consulta, filtros, favoritos e detalhes
site/data/                   Últimos feeds e estado de coleta
site/icon.svg                Ícone original
```

## Créditos e licença

Código sob licença MIT. Os dados do TVmaze continuam sujeitos à [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/); mantenha suas atribuições, inclusive nas traduções. As bases de origem permanecem separadas. Dados, imagens e logotipos do TMDB são usados conforme seus [termos](https://www.themoviedb.org/api-terms-of-use) e atribuição; não são relicenciados como parte do código. Os dados de disponibilidade são creditados ao JustWatch via TMDB. O conteúdo factual adaptado da Wikipédia mantém atribuição e licença CC BY-SA 4.0; os dados estruturados do Wikidata são CC0. Feeds RSS são creditados individualmente; nenhum texto jornalístico ou imagem dos artigos é republicado. Os demais conteúdos são dos respectivos titulares.

This product uses the TMDB API but is not endorsed or certified by TMDB.

OmegaRadar não distribui, baixa ou exibe filmes ou séries.
