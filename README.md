# Ω OmegaRadar

**Seu radar de estreias de filmes e séries.**

O OmegaRadar é um site gratuito, em português brasileiro, criado para acompanhar lançamentos de filmes e séries nos cinemas e nas plataformas digitais. Reúne informações de diferentes fontes em um catálogo de consulta rápida, com prioridade para o Brasil.

Um projeto da [OmegaSoftwareBr](https://omegasoftwarebr.github.io/), desenvolvido por JulianoHOmega.

**[Acesse o OmegaRadar](https://omegaradar.github.io/)** · [Como contribuir](CONTRIBUTING.md) · [Reportar um problema](https://github.com/OmegaRadar/omegaradar.github.io/issues)

## Funcionalidades

- Catálogo de filmes e séries, com pesquisa por título e episódios, incluindo tolerância a pequenos erros de digitação.
- Datas de lançamento no cinema, no streaming e em formato digital.
- Informações de disponibilidade atual nas plataformas de streaming.
- Cronogramas de séries, com temporadas, número e nome dos episódios, datas, horários e duração, quando disponíveis.
- Horários conhecidos convertidos para o horário de Brasília.
- Datas brasileiras priorizadas, com lançamentos internacionais ou globais identificados.
- Classificação de datas confirmadas, previstas e por definir.
- Sinopse breve, imagem e link para o trailer, quando disponíveis.
- Filtros por tipo, período, região, plataforma e situação.
- Visualizações em cartões, agenda e histórico de alterações de lançamento.
- Favoritos armazenados no navegador, sem necessidade de login.
- Interface responsiva e suporte básico à instalação como PWA em navegadores compatíveis.
- Atualizações automáticas a cada seis horas, por meio do GitHub Actions.

O OmegaRadar é uma ferramenta de informação. Não oferece reprodução, download ou hospedagem de filmes e séries.

## Como interpretar as informações

| Identificação | Significado |
| --- | --- |
| **Confirmada** | Data conhecida a partir de uma fonte oficial verificável. |
| **Prevista** | Data informada por um agregador ou anúncio ainda sujeito a alterações. Inclui datas aproximadas. |
| **Por definir** | Informação ainda não divulgada ou identificada pelas fontes. |
| **Brasil** | Lançamento explicitamente relacionado ao mercado brasileiro. |
| **Internacional / global** | Lançamento sem confirmação específica para o Brasil. |

Uma data prevista pode mudar. O dia de lançamento não será apresentado como exato quando a fonte indicar somente mês ou ano. A falta de informações não significa que uma produção foi cancelada.

**Disponibilidade atual não é sinônimo de data futura de estreia.** Um título disponível em determinada plataforma hoje não significa que a data de chegada ao streaming seja conhecida. Lançamentos digitais podem se referir a aluguel ou compra, não necessariamente à assinatura.

## Fontes de dados

| Fonte | Informações utilizadas |
| --- | --- |
| [TVmaze](https://www.tvmaze.com/api) | Séries, episódios, cronogramas, horários de origem, canais e duração. |
| [TMDB](https://developer.themoviedb.org/) | Filmes, séries, dados em português, datas de lançamento, imagens e trailers. |
| [JustWatch via TMDB](https://developer.themoviedb.org/reference/movie-watch-providers) | Disponibilidade atual de filmes e séries nas plataformas, com prioridade para o Brasil. |
| [Wikipédia](https://en.wikipedia.org/) | Calendários públicos de lançamento de filmes. |
| [Wikidata](https://www.wikidata.org/) | Identificadores, títulos localizados e datas com qualificadores regionais. |
| [Cinema e Afins](https://cinemaeafins.com.br/) | Anúncios de lançamentos identificados em feed RSS. |
| [JBox](https://www.jbox.com.br/) | Anúncios de anime, cinema e séries em feed RSS. |
| [Anime News Network](https://www.animenewsnetwork.com/) | Anúncios de anime em feed RSS. |
| [Anime UK News](https://animeuknews.net/) | Anúncios de anime e cinema em feed RSS. |
| Anúncios oficiais complementares | Registros específicos em `site/data/announcements.json`, vinculados à fonte verificável. |

A coleta combina APIs públicas, feeds RSS e extração de tabelas de páginas permitidas. O uso de cada fonte respeita suas condições, limites e atribuições. O coletor evita reproduzir matérias jornalísticas e utiliza apenas dados factuais de lançamento identificáveis.

O catálogo não é uma busca indiscriminada em toda a internet: os resultados dependem das fontes integradas, do período configurado e da disponibilidade das informações. A janela de pesquisa padrão abrange os últimos 30 dias e os próximos 730 dias (aproximadamente dois anos), com prioridade de coleta para os lançamentos próximos.

### Atualizações automáticas

A coleta é programada para **03:17, 09:17, 15:17 e 21:17**, horário de Brasília. O GitHub Actions pode atrasar as execuções.

O coletor utiliza cache HTTP e limites de requisições próprios: uma por segundo ao TVmaze, cinco por segundo ao TMDB e, por padrão, uma por segundo por domínio das fontes web. Em caso de falha de uma fonte, conserva os últimos dados válidos e informa o estado da coleta. O histórico de mudanças conserva alterações conhecidas por até 30 dias, limitado a 500 registros por fonte.

Os visitantes consultam arquivos JSON estáticos. Não precisam de tokens nem consultam diretamente as APIs a cada pesquisa.

### Idioma e tradução

Os dados do TMDB são solicitados em português brasileiro. Quando necessário e possível, o workflow utiliza Argos Translate para traduzir localmente sinopses e títulos de episódios. Os idiomas iniciais são inglês, espanhol, francês, alemão e italiano.

Traduções automáticas são identificadas; títulos originais são preservados quando disponíveis. Informações cuja tradução não estiver disponível não recebem uma tradução inventada.

## Tecnologias

- HTML, CSS e JavaScript, sem necessidade de servidor de aplicação.
- Python e lxml para coleta, normalização e validação.
- JSON para armazenamento dos dados do catálogo.
- GitHub Actions para atualização e publicação.
- GitHub Pages para hospedagem.
- Argos Translate para tradução local opcional.
- Cloudflare Web Analytics para estatísticas de acesso ao site.

## Executar localmente

Clone o repositório e acesse sua pasta:

```bash
git clone https://github.com/OmegaRadar/omegaradar.github.io.git
cd omegaradar.github.io
```

Para apenas visualizar a interface com os dados existentes, use Python para iniciar um servidor local:

```bash
python -m http.server 8000 --directory site
```

Abra [http://localhost:8000](http://localhost:8000) no navegador. Evite abrir o arquivo HTML diretamente, pois a leitura de JSONs pode ser bloqueada.

Para instalar o coletor e executar os testes, utilize Python 3.11 ou superior e Node.js:

```bash
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v
node tests/test_ui_logic.cjs
python scripts/validate.py
```

Para atualizar fontes localmente:

```bash
python scripts/update.py --source tvmaze
python scripts/update.py --source wikipedia
python scripts/update.py --source rss_cinema
```

O comando `python scripts/update.py` consulta todas as fontes configuradas. A atualização altera os arquivos de dados locais.

## Publicar uma instalação própria

1. Crie um fork ou repositório público com branch principal `main`, preservando a estrutura de pastas, inclusive `.github`.
2. Acesse **Settings → Pages → Build and deployment** e escolha **GitHub Actions** como fonte.
3. Configure o TMDB, caso queira habilitar essa fonte.
4. Em **Actions → Atualizar e publicar OmegaRadar**, selecione **Run workflow** na branch `main`.
5. Aguarde a conclusão da coleta, da validação e da publicação.

O workflow necessita de permissão para gravar os JSONs atualizados na branch principal. Se a etapa de publicação falhar, confira se o Pages está habilitado e configurado para GitHub Actions.

### Configuração opcional do TMDB

A API de desenvolvedor do TMDB é gratuita para uso não comercial, nas condições e com a atribuição exigidas pela plataforma. Consulte os [termos da API](https://www.themoviedb.org/api-terms-of-use) e a [documentação](https://developer.themoviedb.org/docs/faq) antes de solicitar acesso.

1. Crie uma conta no [TMDB](https://www.themoviedb.org/).
2. Em [Configurações da API](https://www.themoviedb.org/settings/api), solicite o acesso de desenvolvedor.
3. Copie o **API Read Access Token** — o token longo, não a chave curta.
4. No repositório do GitHub, abra **Settings → Secrets and variables → Actions → New repository secret**.
5. Crie o secret com o nome `TMDB_READ_TOKEN` e o token como valor.
6. Execute o workflow novamente.

O token pertence exclusivamente ao ambiente de coleta. Nunca o inclua no código, nos JSONs, no README ou em commits públicos. As outras fontes continuam funcionando sem o TMDB.

### Personalizar a coleta

O arquivo `config.json` permite ajustar a cobertura:

| Parâmetro | Finalidade |
| --- | --- |
| `past_days` | Janela anterior de lançamentos (padrão: 30 dias). |
| `future_days` | Janela futura (padrão: 730 dias, aproximadamente dois anos). |
| `tvmaze_max_shows` | Limite de séries descobertas no TVmaze (220). |
| `tvmaze_near_min_shows` | Reserva de até 140 séries com datas nos próximos 180 dias ou período recente; vagas restantes cobrem datas mais distantes. |
| `tvmaze_recheck_max_shows` | Até 35 séries adicionais a reconsultar quando saírem da agenda. |
| `tmdb_pages_per_query` | Até 5 páginas por consulta de descoberta para lançamentos recentes e dos próximos 180 dias. |
| `tmdb_far_pages_per_query` | Até 2 páginas por consulta em cada faixa distante (181–365 dias e 366–730 dias). |
| `tmdb_recheck_max_titles` | Até 180 títulos anteriormente programados a reconsultar, priorizando as datas mais próximas. |
| `tmdb_max_season_details` | Até 4 temporadas por série com detalhes completos consultados, priorizando a temporada atual/próxima; outras temporadas anunciadas mantêm suas informações básicas. |
| `watchlist_movies`, `watchlist_series`, `watchlist_tvmaze` | IDs de obras específicas a acompanhar nas respectivas fontes. |
| `wikidata_enrichment` | Ativa ou desativa o enriquecimento usando Wikidata. |

Nas variáveis do GitHub Actions, `RADAR_TRANSLATE=false` desativa a etapa de tradução e `RADAR_LANGUAGES` permite configurar os idiomas, de acordo com os modelos disponíveis no Argos Translate.

Se estiver hospedando uma cópia independente, substitua o token do Cloudflare Web Analytics presente no HTML pelo token de seu próprio site, ou remova o snippet de Analytics.

## Estrutura do projeto

```text
.github/workflows/radar.yml     Atualização e publicação automáticas
config.json                    Configurações do coletor
requirements.txt               Dependências Python
docs/announcement-example.json Exemplo de anúncio complementar
scripts/
  update.py                    Coleta e normalização
  http_client.py               Cliente HTTP, limites e cache
  web_sources.py               Feeds RSS, Wikipédia e Wikidata
  translate.py                 Tradução opcional
  validate.py                  Validação antes da publicação
site/
  index.html                   Interface do site
  style.css                    Identidade visual e responsividade
  app.js                       Catálogo, filtros e interações
  data/                        Dados coletados e estado das fontes
  sw.js                        Cache básico e suporte PWA
  manifest.webmanifest         Manifesto do site
tests/                         Testes do coletor e da interface
```

## Contribuições

Sugestões, correções de informações e melhorias no código são bem-vindas. Consulte o [CONTRIBUTING.md](CONTRIBUTING.md) para conhecer o fluxo de contribuição e as regras de validação dos dados.

## Licença e créditos

O código do OmegaRadar está disponível sob a [licença MIT](LICENSE). Dados, imagens, logotipos e marcas de terceiros não são relicenciados pela licença do código-fonte.

- **TVmaze:** dados sob [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/).
- **TMDB:** uso condicionado aos [termos da API](https://www.themoviedb.org/api-terms-of-use).
- **JustWatch:** informações de disponibilidade fornecidas via TMDB.
- **Wikipédia:** atribuição e licença [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/).
- **Wikidata:** dados estruturados sob CC0.
- **Feeds RSS:** informações factuais creditadas às respectivas fontes, sem reprodução de artigos ou imagens das matérias.

This product uses the TMDB API but is not endorsed or certified by TMDB.

## Outros projetos OmegaSoftwareBr

- [OmegaSub](https://omegasub.github.io/) — legendas em português brasileiro para filmes e séries.
- [OmegaCollection](https://omegacollection.github.io/) — gerenciador de bancos de dados pessoais, coleções e registros.
- [OmegaPs2Store](https://omegaps2store.github.io/) — pesquisa de jogos e arquivos de PlayStation 2.
- [OmegaPassword](https://omegapassword.github.io/) — cofre de senhas criptografado e offline.

Conheça todos os projetos em [OmegaSoftwareBr](https://omegasoftwarebr.github.io/).

## Acompanhe

[Instagram](https://www.instagram.com/julianohenich/) · [Facebook](https://www.facebook.com/juliano.henich) · [YouTube](https://www.youtube.com/@JulianoHOmega)
