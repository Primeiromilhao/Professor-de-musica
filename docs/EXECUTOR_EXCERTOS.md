# Modo «🎻 Excertos Hermes (Escola)» no bot Executor

O bot **Executor_primeiro_milhao** corre no PC do Bruno, por isso este modo é acrescentado **lá**, pelo próprio
Executor. Basta mandar-lhe a ordem abaixo (modo «🧠 Executor (dar ordens)»).

## Ordem para colar no Executor

> No bot Executor, acrescenta ao menu de modos um botão **«🎻 Excertos Hermes (Escola)»**, logo abaixo de
> «Hermes — motor de áudio».
> Quando eu estiver nesse modo e mandar uma **foto** ou um **PDF** (como foto ou como ficheiro), descarrega o
> ficheiro para uma pasta temporária e chama
> `enviar_excerto(caminho, legenda)` do ficheiro `integracoes/executor_excertos.py` do clone local do
> repositório **Professor-de-musica** (faz `git pull` primeiro para teres esse ficheiro). A legenda da
> mensagem é o nome do excerto (pode vir vazia). Responde-me com o texto que a função devolver.
> Ao entrar no modo, diz-me: «Mande a foto ou o PDF do excerto (o nome na legenda, se quiser).»
> Se o clone não estiver na pasta acima de `integracoes`, define a variável HERMES_REPO com o caminho do clone.
> Não mudes mais nada no Executor.

## O que acontece depois
1. A função põe a foto em `08_DADOS/excertos/entrada/` e faz push para o `main`.
2. O **PC** (bot Executor, `processar_pendentes`) transcreve as notas com o Claude Code na sessão da Editora,
   junta o excerto ao banco com a imagem, apaga-a da entrada, publica o site e avisa no Telegram. Se o Claude não
   responder, a foto fica na entrada e o bot volta a tentar; se for ilegível, vai para `nao_lidos/`.
3. Só no workflow manual «Excertos — entrada» (alternativa): se os segredos `TELEGRAM_AVISO_TOKEN` (o token do **Executor**) e `TELEGRAM_DONO` (o seu número) estiverem no
   GitHub, o Bruno recebe no Telegram «🎻 … já está nos Excertos» com o botão **▶ Estudar agora**.

## Segredos no GitHub (Settings → Secrets and variables → Actions)
- `ANTHROPIC_API_KEY` — só para o workflow manual; no PC não é preciso.
- `TELEGRAM_AVISO_TOKEN` — opcional: o token do Executor, só para **enviar** o aviso (não lê mensagens).
- `TELEGRAM_DONO` — opcional: o seu número no Telegram.
- **Não** pôr o token do Executor em `TELEGRAM_TOKEN`: esse é só para um bot separado (docs/TELEGRAM_EXCERTOS.md);
  dois programas a ler as mensagens do mesmo bot atrapalham-se.

## A partir da partitura
Na partitura (Escola), marque o trecho → **📤 Enviar para os Excertos** → **Enviar pelo Telegram** → escolha a
conversa com o **Executor** (no modo Excertos Hermes). O nome do trecho vai na legenda.
