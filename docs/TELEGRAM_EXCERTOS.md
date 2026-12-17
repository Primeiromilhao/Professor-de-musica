# Excertos pelo Telegram — como ligar (uma vez só)

O bot corre no GitHub (não precisa do PC). Fica pronto depois destes 3 passos:

1. **Criar o bot**: no Telegram, abrir **@BotFather** → `/newbot` → dar um nome (ex.: «HERMES Excertos»).
   O BotFather devolve um **token** (algo como `123456:ABC…`). Guardá-lo — não o colar em conversas.
2. **Chave do Claude** (faz a transcrição das fotos): em console.anthropic.com → API Keys → criar uma chave.
   Cada excerto custa cêntimos.
3. **Pôr os segredos no GitHub**: repositório `Professor-de-musica` → Settings → Secrets and variables →
   Actions → *New repository secret*:
   - `TELEGRAM_TOKEN` = o token do BotFather
   - `ANTHROPIC_API_KEY` = a chave do Claude
   - `TELEGRAM_DONO` = o seu número no Telegram. Para o saber: depois de pôr o `TELEGRAM_TOKEN`, mande
     qualquer mensagem ao bot; em até 5 minutos ele responde «O seu número no Telegram é …».

## Usar
- `/excertos` (ou qualquer mensagem) → menu: **➕ Adicionar**, **📚 Os meus excertos**, **🗑 Excluir**.
- **Adicionar**: mande a foto ou o PDF (nome na legenda, se quiser). O bot transcreve nota a nota, guarda em
  `08_DADOS/excertos/excertos.json` + `excertos/<id>.jpg`, faz commit no `main` e publica o site.
  O excerto aparece com 🕓 «por conferir»: ouça-o ao lado da foto e carregue em **✅ Conferido**.
- **Excluir**: escolhe o excerto pelo nome e confirma.

## Limites
- O bot acorda de 5 em 5 minutos (o GitHub às vezes atrasa): a resposta pode levar alguns minutos.
- A transcrição automática pode errar (sobretudo em fotos tortas ou escuras). Por isso entra «por conferir»
  e as leituras incertas vêm listadas na mensagem e na página.
- Tercinas (de semicolcheia, colcheia e semínima) e mudanças de armação a meio são suportadas; várias vozes ainda não.
