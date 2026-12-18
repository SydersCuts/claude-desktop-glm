# claude-desktop-glm

[English](README.md) · Português · [Español](README.es.md)

Rode os modelos GLM da Z.ai dentro do app do Claude no macOS, volte para a sua conta Claude com um clique e continue a mesma tarefa depois da troca.

O app do Claude já tem um modo de terceiros que conversa com qualquer gateway compatível com a API da Anthropic. Este projeto configura esse modo para a Z.ai e acrescenta o que falta no app:

- GLM Setup, um app pequeno que guarda a sua chave da Z.ai nas Chaves do macOS, testa se ela funciona e grava a configuração do gateway. Você não precisa mexer no formulário do app.
- Claude-GLM Switch, que fecha o Claude, troca o modo e abre de novo. A sua conta Claude continua conectada.
- Passagem de contexto entre os modos. Os dois modos usam o mesmo `~/.claude` (memória, `CLAUDE.md`, skills), mas cada um tem a própria lista de conversas. Um gancho `SessionStart` percebe quando a última conversa numa pasta aconteceu no outro modo e passa o final dela para a sessão nova, e você continua de onde parou.
- ask_glm, uma ferramenta MCP para perguntar algo ao GLM de dentro de um chat normal do Claude, sem trocar de modo.

Não há proxy nem processo rodando em segundo plano, e o código usa só a biblioteca padrão do Python.

## Requisitos

- macOS e o app do Claude numa versão com inferência de terceiros (Developer → Configure Third-Party Inference)
- Uma chave da API da Z.ai com saldo ou com o GLM Coding Plan
- Python 3.8 ou mais novo. O `/usr/bin/python3` funciona depois de instalar as ferramentas de linha de comando da Apple (`xcode-select --install`)

## Instalação

```bash
git clone https://github.com/SydersCuts/claude-desktop-glm.git
cd claude-desktop-glm
./install.sh --lang pt-BR
```

Opções: `--lang en|pt-BR|es`, `--no-hook` para não instalar a passagem de contexto, `--no-mcp` para não instalar o ask_glm.

O instalador copia o código para `~/.local/share/claude-desktop-glm`, cria os dois apps em `/Applications` (ou em `~/Applications`, se não tiver permissão na primeira), adiciona o gancho ao `~/.claude/settings.json` e registra o servidor MCP. Para atualizar, rode de novo.

## Uso

1. Abra o GLM Setup, cole a sua chave e escolha o modelo do ask_glm.
2. Abra o Claude-GLM Switch sempre que quiser trocar de modo.
3. No modo GLM, trabalhe na aba Code. O seletor de modelos mostra "GLM (Z.ai)", "GLM (Z.ai) médio" e "GLM (Z.ai) rápido".

Para testar a passagem, comece uma sessão num modo, troque, abra uma sessão nova na mesma pasta e pergunte o que você estava fazendo.

## Idiomas

Os apps e as mensagens existem em inglês, português do Brasil e espanhol, e seguem o idioma do macOS. Para mudar, use o botão "Idioma…" no GLM Setup, passe `--lang` ao instalador ou rode:

```bash
python3 ~/.local/share/claude-desktop-glm/src/glmctl.py lang pt-BR
```

Para incluir um idioma, copie `locales/en.json` para `locales/<código>.json`, traduza os valores e acrescente o código em `LANGUAGES`, no `src/common.py`. Os testes conferem se todos os arquivos têm todas as chaves.

## Como funciona

O app guarda o modo em `~/Library/Application Support/Claude-3p/claude_desktop_config.json` (`"deploymentMode": "1p"` ou `"3p"`) e a configuração do gateway em `Claude-3p/configLibrary/`. O GLM Setup grava ali uma entrada que aponta para `https://api.z.ai/api/anthropic`.

O app recusa IDs de modelo que pareçam de outro fornecedor, incluindo qualquer um com `glm` no nome. O endpoint da Z.ai aceita IDs de modelos Claude e responde com o GLM, então a entrada lista `claude-opus-5-5`, `claude-sonnet-5-5` e `claude-haiku-5-5` com nomes de GLM. Quem decide qual modelo GLM responde é a Z.ai.

Pelo mesmo motivo, o gancho de passagem não consegue distinguir os modos pelo nome do modelo. Ele lê o campo `entrypoint` que o app grava em cada linha da conversa (`claude-desktop-3p` no modo de terceiros) e, se não houver, usa o formato do ID da mensagem.

## Limitações

- Os arquivos que este projeto edita não são documentados. Uma atualização do app pode mudá-los; se algo parar de funcionar, veja as issues.
- No modo de terceiros, a aba Cowork roda com configuração própria e isolada, então o gancho e o ask_glm não chegam lá. Use a aba Code.
- O app guarda a chave do gateway em texto puro no próprio arquivo de configuração. É assim que o app armazena.
- As conversas do modo GLM aparecem com nomes de modelos Claude, porque são esses os IDs enviados à Z.ai.

## Desinstalação

```bash
./uninstall.sh
```

Isso remove os apps, o gancho e as entradas do MCP. A sua chave fica nas Chaves do macOS até você apagar; o script mostra o comando. A entrada do GLM no app do Claude também fica, e você pode removê-la em Developer → Configure Third-Party Inference.

## Testes

```bash
python3 -m unittest discover tests
```

Os testes usam uma pasta pessoal temporária e nunca mexem nas suas configurações reais nem nas Chaves.

## Licença

MIT. Sem vínculo com a Anthropic ou com a Z.ai.
