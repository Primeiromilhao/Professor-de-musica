# 🎻 HERMES Violin Lab v4.6

**Plano de Prática Inteligente para Violino** — Suzuki + Ševčík + Kayser + Repertório Real

## ✨ Funcionalidades

- **Pauta Musical em Tela Branca** — VexFlow com graus funcionais (Tónica, Dominante, Sensível…)
- **Escala Ascendente e Descendente** — geração matemática perfeita sem saltos de oitava
- **Áudio PolySynth** — Tone.js offline, sem dependências externas
- **Métodos de Estudo** — Ševčík Op.1, Kayser Op.20, Flesch, Galamian, Suzuki Vol.1
- **Método Suzuki** — 6 passos guiados (Ouvir → Cantar → Imitar → Repetir → Tocar → Revisar)
- **Acordes de Sustentação** — tabela de graus com playback interativo
- **Círculo das Quintas** — navegação interativa entre tonalidades
- **Exportação WAV + PDF** da pauta
- **Dashboard de Progresso** — XP, Streak, Rank, Tonalidades dominadas

## 🎯 Assistente de Dedilhados (PDF → PDF anotado)

Entrega o PDF de uma partitura de violino e recebe o mesmo PDF anotado com dedilhados,
cordas, posições, mudanças de posição e arcadas:

Na plataforma: botão **🎻 Fazer dedilhado** no topo — aceita **PDF**, **foto** ou **link** e devolve sempre PDF,
com **duas propostas** (mais confortável · escola/época), **dedo + corda em numeração romana** («4 II»),
**linhas de corda** («III ·····┐») e a opção de **dedilhar só um trecho** seleccionado na partitura.

**Ligar o motor:** Windows → duplo clique em `INICIAR_HERMES.bat`; Mac/Linux → `./iniciar_hermes.sh`
(o site no GitHub Pages não consegue correr o motor sozinho).

```bash
pip install -r requirements.txt
python -m violin_annotator.server                 # plataforma + motor em http://localhost:8000
python -m violin_annotator partitura.pdf -o saida # ou pela linha de comandos
```

Documentação: [`violin_annotator/README.md`](violin_annotator/README.md) · exemplos em [`exemplos/`](exemplos/).

### Partituras dentro do HERMES

- **Ver partitura / Ver lição:** abre o visualizador interno (PDF.js incluído; funciona no GitHub Pages e no telemóvel).
- **Baixar PDF:** acção separada.
- **Original e anotado:** cada obra guarda o *Original* e a versão *Com dedilhado* lado a lado; o original nunca é alterado.
- **Ciclo de cada sessão de concerto:** trecho → problema → competência → dedilhado → método → exercício → retorno ao trecho.

Arquitectura: [`docs/ARQUITETURA_ESTUDO.md`](docs/ARQUITETURA_ESTUDO.md) · Auditoria: [`docs/AUDITORIA_HERMES_2026-11-19.md`](docs/AUDITORIA_HERMES_2026-11-19.md).

## 🚀 Como Usar

Use o site publicado, ou sirva a pasta localmente: `python -m violin_annotator.server` e abra http://localhost:8000 (inclui o motor de dedilhado). Abrir `index.html` directamente (`file://`) não funciona: o navegador bloqueia a leitura dos ficheiros JSON.

## 🌐 Acesso Online

Disponível em: **https://primeiromilhao.github.io/Professor-de-musica/**

## 📚 Métodos Pedagógicos

| Método | Uso |
|--------|-----|
| Suzuki Vol. 1 | Escala base e audiação |
| Ševčík Op.1 | Técnica de dedilhado |
| Kayser Op.20 | Estudos progressivos |
| Flesch Scale System | Escalas avançadas |
| Galamian | Técnica de arco |

---
*Desenvolvido com HTML, CSS, JavaScript, VexFlow e Tone.js*
