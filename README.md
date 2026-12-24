# Fiscaliza Arcos — Kit Gratuito (100% seu)

Este kit coloca no ar, **de graça**, um painel público que lê todos os dias os dados oficiais da Câmara Municipal de Arcos-MG no SAPL (`https://sapl.arcos.mg.leg.br`) usando GitHub + GitHub Actions + GitHub Pages.

## O que tem dentro da pasta

- `cidade.json` — Configurações de Arcos-MG (URLs oficiais, contatos, data do mandato e campo para o subsídio oficial).
- `robo/coletar.py` — Robô em Python que consulta a API pública do SAPL, separa **homenagens** de **trabalho real** (pedidos nos bairros, perguntas/cobranças, propostas de lei) e gera `site/dados.json`.
- `site/index.html` — Página pronta para celular e computador, com busca por bairro/rua, crachás dos vereadores, presença e botões **Como cobrar** + **Modelo LAI**.
- `.github/workflows/atualizar.yml` — Automação gratuita do GitHub Actions que roda o robô duas vezes por dia sozinho (05:17 e 14:43 de Brasília).

## Passo a passo para colocar no ar (5 minutos)

1. **Crie uma conta gratuita** no [GitHub](https://github.com/) (se ainda não tiver).
2. **Crie um repositório público**, por exemplo: `fiscaliza-arcos`.
3. **Suba o conteúdo de dentro desta pasta** (`robo`, `site`, `cidade.json`, `README.md`) na raiz do repositório.
   - *Atenção:* não suba a pasta `fiscaliza-arcos/` por fora; arraste os **itens de dentro** dela.
4. **Crie a automação** (se o upload pelo navegador pular a pasta oculta `.github`):
   - No GitHub, clique em **Add file > Create new file**.
   - Digite exatamente o caminho: `.github/workflows/atualizar.yml`.
   - Cole o conteúdo do arquivo `.github/workflows/atualizar.yml` deste kit e clique em **Commit changes**.
5. **Ative o robô pela primeira vez**:
   - Vá na aba **Actions** > clique em **Atualizar Fiscaliza Arcos** > **Run workflow**.
   - Aguarde a bolinha ficar verde (normalmente 1 a 3 minutos).
6. **Ligue o site gratuito (GitHub Pages)**:
   - Vá em **Settings > Pages**.
   - Em *Build and deployment*, selecione **Deploy from a branch**, branch `main`, pasta `/site` (ou `/` se preferir ajustar) e clique em **Save**.
   - Se selecionar `/site`, certifique-se de que o site abra em `https://SEU-USUARIO.github.io/fiscaliza-arcos/`.

> **Dica de segurança:** se o botão *Deploy from a branch* só oferecer `/ (root)` ou `/docs`, você pode mover `index.html` e `dados.json` para `docs/` ou usar Netlify gratuito apontando a pasta de publicação para `site`.

## Como ativar o contador de salário (sem chutar valor)

1. Abra no portal oficial da Câmara de Arcos (`https://www.arcos.mg.leg.br/leis/lei-municipal/resolucao`) a **Resolução nº 901/2023** e a **Resolução nº 916/2026** (que trata da recomposição anual).
2. Confira o valor exato do subsídio mensal do vereador.
3. Edite o campo `"salario_mensal_estimado"` no `cidade.json` (por exemplo: `6500.00`, usando ponto no lugar da vírgula).
4. Salve no GitHub — na próxima execução do robô o contador liga automaticamente.

## 6 regras para manter o projeto seguro e blindado

1. **Somente dado oficial:** todo número e documento sai do SAPL ou de resposta oficial da LAI.
2. **Link da fonte sempre visível:** ninguém precisa acreditar em você — basta clicar em *Ver no SAPL* ou *Abrir PDF*.
3. **Zero ataque pessoal ou adjetivo:** apresente fatos, datas e contagens. Não use palavras como "vagabundo", "ladrão" ou juízos morais.
4. **Diferencie ausência de falta não justificada:** só chame de "falta sem justificativa" se o próprio sistema da Câmara registrar assim.
5. **Deixe claro que é independente:** mantenha o aviso de rodapé sem vínculo com partidos, Câmara ou Prefeitura.
6. **Corrija rápido se houver retificação:** se a Câmara corrigir um dado no SAPL ou enviar comprovante oficial, atualize imediatamente e registre a data da conferência.
