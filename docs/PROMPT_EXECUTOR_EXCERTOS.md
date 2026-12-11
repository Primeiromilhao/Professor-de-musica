# Prompt para a conversa com acesso ao bot Executor

Copiar tudo o que está dentro do bloco e colar na outra conversa.

```
Contexto: tenho o bot do Telegram «Executor_primeiro_milhao», que corre no meu PC e tem um menu de modos
(Computador, Automático, Executor, …, «🎻 Hermes — motor de áudio (Escola de Música)»). Quero acrescentar-lhe
um modo novo para a minha escola de violino HERMES (repositório GitHub Primeiromilhao/Professor-de-musica,
site https://primeiromilhao.github.io/Professor-de-musica/). Responde em português europeu, relatórios curtos.

O QUE QUERO
1. No menu de modos, um botão novo «🎻 Excertos Hermes (Escola)», logo abaixo de «Hermes — motor de áudio».
2. Ao entrar no modo, o bot diz: «Mande a foto ou o PDF do excerto (o nome na legenda, se quiser).» e mostra
   3 botões: «➕ Adicionar excerto», «📚 Os meus excertos», «🗑 Excluir excerto».
3. Adicionar: quando eu mandar uma FOTO ou um PDF (como foto ou como ficheiro) nesse modo, o bot descarrega-o e
   chama a função já pronta no repositório:
       from executor_excertos import enviar_excerto      # ficheiro integracoes/executor_excertos.py
       texto = enviar_excerto(caminho_do_ficheiro, legenda_da_mensagem)
   e responde-me com `texto`. A função copia o ficheiro para 08_DADOS/excertos/entrada/ do clone local do
   Professor-de-musica (variável HERMES_REPO, ou a pasta acima de integracoes/) e faz git push para o main.
   No GitHub, o workflow «Excertos — entrada» (.github/workflows/excertos_entrada.yml) transcreve as notas com
   o Claude (tools/telegram_excertos.py --entrada), junta o excerto ao banco 08_DADOS/excertos/excertos.json
   com a imagem em excertos/<id>.jpg, publica o site e, se houver os segredos TELEGRAM_AVISO_TOKEN (token do
   Executor) e TELEGRAM_DONO (o meu número), manda-me «🎻 … já está nos Excertos» com o botão «▶ Estudar agora».
   O excerto entra «por conferir» (estado PENDING_CONFERENCIA) até eu o ouvir e confirmar.
4. Os meus excertos: ler 08_DADOS/excertos/excertos.json (depois de git pull) e mostrar um botão por excerto,
   com o título (🕓 antes se estado == "PENDING_CONFERENCIA"), que abre
   https://primeiromilhao.github.io/Professor-de-musica/excertos.html#<id>
   e, para os pendentes, um botão «✅ Conferido» que muda estado para "CONFERIDO" (e tira « — POR CONFERIR» do
   campo fonte), faz commit e push.
5. Excluir: mostrar os excertos pelo nome; ao escolher, pedir confirmação; depois tirar o excerto do banco,
   apagar a imagem excertos/<id>.jpg, commit e push. (As funções `remover` e `conferir` de
   tools/telegram_excertos.py já fazem isto sobre o dicionário do banco; podem ser reutilizadas.)

REGRAS
- Não mexer em mais nada do Executor (os outros modos ficam iguais).
- O Executor é o único programa a ler as mensagens deste bot: o token dele NÃO vai para o segredo
  TELEGRAM_TOKEN do GitHub (esse é de um bot separado que não vamos usar).
- Ficheiros em UTF-8. Não pôr chaves nem tokens no repositório.
- No fim: testar com uma foto real (pode ser a do Czardas, excertos/czardas_monti_allegro_vivo.jpg), confirmar
  que o ficheiro chegou a 08_DADOS/excertos/entrada no GitHub e que o workflow «Excertos — entrada» correu.
  Se faltar o segredo ANTHROPIC_API_KEY no GitHub, avisar-me (o workflow deixa a foto na entrada sem a ler).
- Depois de testar, dizer-me em 3 linhas o que mudou no Executor e o que falta da minha parte.
```
