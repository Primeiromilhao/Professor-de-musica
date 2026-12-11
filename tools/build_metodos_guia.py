#!/usr/bin/env python3
"""Gera 08_DADOS/metodos_guia.json: a área «Métodos» do HERMES (pedido do Bruno, 11/12/2026).

Cada método: o que treina, PDF (se está no HERMES), como estudar, sequência, lições (página verificada
no PDF) e ligações a outros métodos. Regra: cada indicação traz a fonte; o que é proposta do HERMES
vem marcado «proposta» e o que falta vem «PENDENTE». Páginas verificadas visualmente (11/12/2026).
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

FONTES = {
    "singer": ["Kreutzer, 42 Estudos, ed. Edmund Singer (Schirmer, vol. 230) — notas do editor no próprio PDF", None],
    "kross": ["Fiorillo, 36 Estudos, ed. Emil Kross (Carl Fischer) — prefácio e notas no próprio PDF", None],
    "winn": ["E. L. Winn, «How to Study Fiorillo» (Carl Fischer, 1913), domínio público",
             "https://www.gutenberg.org/ebooks/65129"],
    "dont37": ["Dont Op. 37 — título do autor: «Preparatory Exercises to the Studies of R. Kreutzer and P. Rode»", None],
    "henle": ["Henle HN 1176 — Dont Op. 37, exercícios preparatórios para Kreutzer e Rode",
              "https://henle.de/24-Preparatory-Exercises-to-the-Studies-of-Kreutzer-and-Rode-for-Violin-solo-op.-37/HN-1176"],
    "kaplunas": ["D. Kaplunas, tese DMA (Univ. Georgia, 2008) — ordem sugerida para Dont Op. 35; a técnica, não a numeração, decide a ordem",
                 "https://getd.libs.uga.edu/pdfs/kaplunas_daniel_200805_dma.pdf"],
    "vc_k2": ["violinist.com — professores: o Kreutzer começa normalmente pelo n.º 2",
              "https://www.violinist.com/discussion/archive/4158/"],
    "vc_kgr": ["violinist.com — agrupamento dos 42 Kreutzer (fundamentais, trilos, elaboração, polifonia)",
               "https://www.violinist.com/discussion/thread.cfm?page=126"],
    "strings_sev": ["Strings Magazine — Ševčík: Op. 1 Vol. 1 com a 1.ª posição firme, Vol. 2 com as posições; Op. 8/9 como desvios",
                    "https://stringsmagazine.com/otakar-sevciks-pursuit-of-perfection-changed-how-violin-parts-are-played/"],
    "vc_sev": ["violinist.com — Ševčík: um exercício por semana, devagar; cerca de 5 exercícios / 20–30 min por dia",
               "https://www.violinist.com/discussion/archive/14807/"],
    "wiki_dounis": ["Wikipedia — Demetrius Constantine Dounis", "https://en.wikipedia.org/wiki/Demetrius_Constantine_Dounis"],
    "vc_dounis": ["violinist.com — como estudar Dounis (Daily Dozen; parar na tensão; distribuir pela semana)",
                  "https://www.violinist.com/discussion/thread.cfm?page=4901"],
    "dounis_op20": ["D. C. Dounis, «The Violin Players' Daily Dozen» Op. 20 (Harms, 1925): índice, regras e instruções do próprio livro", None],
    "collins": ["A. Collins — Dounis: os exercícios de mudança abrem o estudo, antes das escalas", "https://anthonycollinsfilm.com/dounis/"],
    "imslp_dounis": ["IMSLP — obras de Dounis (Op. 12, 20, 36 em domínio público; descarregar aceitando o aviso do site)",
                     "https://imslp.org/wiki/Category:Dounis,_Demetrius_Constantine"],
    "imslp_flesch": ["IMSLP — Carl Flesch (Scale System)", "https://imslp.org/wiki/Category:Flesch,_Carl"],
    "flesch_gal": ["ViolinSchool — Flesch diz o que estudar, Galamian como estudar (ritmos e arcadas variadas)",
                   "https://violinschool.com/?p=8013"],
    "schr_vs": ["ViolinSchool — Schradieck: não é para «acabar o livro» nem correr; misturar e variar os exercícios",
                "https://www.violinschool.com/?p=7673"],
    "progressao": ["Progressão habitual: Wohlfahrt → Kayser → Mazas → Kreutzer → Fiorillo → Rode → Dont Op. 35 → Paganini",
                   "https://orchestrakingdom.com/etudes"],
}

# ---- Kreutzer (ed. Singer): página do PDF onde começa cada estudo (verificada) + nota do editor
K_PAG = {1: 7, 2: 8, 3: 9, 4: 10, 5: 11, 6: 12, 7: 13, 8: 14, 9: 16, 10: 18, 11: 20, 12: 21, 13: 22, 14: 24, 15: 26,
         16: 27, 17: 28, 18: 30, 19: 32, 20: 34, 21: 35, 22: 36, 23: 38, 24: 40, 25: 42, 26: 44, 27: 46, 28: 48, 29: 50,
         30: 52, 31: 54, 32: 56, 33: 57, 34: 58, 35: 60, 36: 62, 37: 64, 38: 66, 39: 68, 40: 70, 41: 71, 42: 72}
# Onde começa o ESTUDO (não as variantes): alguns números da ed. Singer abrem com caixas de variantes
# de arco/ritmo para praticar; o estudo começa na indicação de andamento. Verificado à vista em 11/12/2026.
K_INI = {n: (p, 0) for n, p in K_PAG.items()}
K_INI.update({1: (7, .12), 2: (8, .68), 3: (9, .46), 5: (11, .37), 8: (14, .24), 16: (27, .1), 19: (32, .16),
              21: (35, .23), 22: (36, .13)})
K_VAR = {2: (8, 0, .68), 5: (11, 0, .37), 8: (14, 0, .24), 19: (32, 0, .16), 21: (35, .19, .23), 22: (36, 0, .13)}


def zonas_estudos(ini, var, n_paginas):
    """Zona de cada estudo e das suas variantes: vai do seu início até à fronteira seguinte
    (início de outro estudo ou de um bloco de variantes)."""
    fronteiras = sorted(set(list(ini.values()) + [(v[0], v[1]) for v in var.values()]))

    def ate(p, y):
        nxt = next((b for b in fronteiras if b > (p, y)), None)
        if nxt is None:
            return n_paginas, 1
        p2, y2 = nxt
        return (p2 - 1, 1) if y2 <= 0.06 else (p2, y2)

    out = {}
    for n, (p, y0) in ini.items():
        fim, y1 = ate(p, y0)
        z = {"pagina": p, "paginaFim": fim, "y0": y0, "y1": y1}
        if n in var:
            vp, vy0, vy1 = var[n]
            vf, vy1b = ate(vp, vy0)
            z["variantes"] = {"pagina": vp, "paginaFim": vf, "y0": vy0, "y1": vy1b if vy1 is None else vy1}
        out[n] = z
    return out

K_ZONA = zonas_estudos(K_INI, K_VAR, 76)
K_NOTA = {
    2: "Variantes de arco do editor: arco inteiro, talão, ponta, metade; staccato firme; arco saltado no meio.",
    3: "Pode estudar-se com as mesmas arcadas do n.º 2.",
    4: "Staccato: muito devagar no início, pulso solto, todas as notas iguais e o arco sem sair da corda.",
    5: "Arco largo (broad stroke).",
    6: "Martelé firme perto da ponta; todas as notas iguais em força (mais pressão nas notas em arco para cima).",
    7: "Arcada como no n.º 6.",
    11: "Mudanças: deslizar leve e rápido, sem se ouvirem as notas intermédias.",
    13: "Manter os dedos pousados sempre que possível.",
    27: "Metade superior do arco.",
    28: "Staccato firme na ponta.",
    29: "Tranquilo e muito igual.",
    32: "Primeiro com 2 arcos por compasso.",
    36: "Golpe muito firme na ponta.",
    42: "Staccato leggiero.",
}
K_GRUPOS = [
    {"nome": "Fundamentais (arco e mão esquerda)", "de": 1, "ate": 14},
    {"nome": "Trilos", "de": 15, "ate": 22},
    {"nome": "Elaboração (posições e arcadas)", "de": 23, "ate": 31},
    {"nome": "Polifonia (cordas duplas e acordes)", "de": 32, "ate": 42},
]

# ---- Fiorillo (ed. Kross): página do PDF + resumo de E. L. Winn (1913)
F_PAG = {1: 5, 2: 6, 3: 7, 4: 8, 5: 9, 6: 10, 7: 11, 8: 12, 9: 12, 10: 14, 11: 15, 12: 16, 13: 18, 14: 20, 15: 21,
         16: 22, 17: 23, 18: 24, 19: 25, 20: 26, 21: 28, 22: 29, 23: 30, 24: 31, 25: 32, 26: 32, 27: 34, 28: 36,
         29: 38, 30: 40, 31: 41, 32: 42, 33: 43, 34: 44, 35: 46, 36: 48}
# Fiorillo (ed. Kross): onde começa cada estudo (muitos começam a meio da página, depois do texto).
F_INI = {1: (5, .28), 2: (6, .31), 3: (7, .49), 4: (8, .17), 5: (9, .18), 6: (10, 0), 7: (11, 0), 8: (12, .17),
         9: (12, .74), 10: (14, 0), 11: (15, 0.27), 12: (16, 0.48), 13: (18, 0.37), 14: (20, 0.53), 15: (21, 0.11),
         16: (22, 0.1), 17: (23, 0.13), 18: (24, 0.15), 19: (25, 0), 20: (26, .15), 21: (28, .15), 22: (29, 0.23),
         23: (30, 0.12), 24: (31, 0.08), 25: (32, 0.1), 26: (32, .71), 27: (34, 0), 28: (36, 0.1), 29: (38, 0),
         30: (40, 0.12), 31: (41, .24), 32: (42, .07), 33: (43, .05), 34: (44, .12), 35: (46, .07), 36: (48, .14)}
# variantes: n.º 2 — maneiras de fazer o trilo acompanhado; n.º 36 — 15 arpejos para tocar os acordes
F_VAR = {2: (7, .19, .33), 36: (48, .34, None)}
F_ZONA = zonas_estudos(F_INI, F_VAR, 52)
F_ZONA[36]["variantes"].update(paginaFim=48, y1=1)
F_NOTA = {
    1: "Largo forte, a contar 4 muito devagar; som cheio e igual — bom para quem perde som na ponta.",
    2: "Maestoso marcial: arco largo e acentos fortes; as duas primeiras notas com o arco todo.",
    3: "Staccato em arco para cima (corrido e misto com legato), terço superior; braço livre.",
    4: "Um dos mais úteis: golpe largo, ligeiramente destacado, metade inferior; cordas duplas e terças.",
    5: "Estudar com o Ševčík, Escola do Arco (Op. 2): arcadas variadas sistemáticas.",
    6: "Andante sciolto: notas leves no meio/metade superior, trilos acentuados; cuidado com a afinação.",
    7: "Adagio: arco cheio, som largo e livre, grande dignidade; graduar crescendo e diminuendo.",
    8: "Muito matizado; pode contar-se a 8. Juntar o Kreutzer n.º 2 e escalas lentas com crescendo/diminuendo.",
    9: "Allegro no terço/metade superior, golpe largo e livre (não martelé).",
    10: "Metade superior, forte; na 5.ª posição o 1.º dedo fica pousado — não o soltar nas posições altas.",
    11: "Antebraço livre; trilo acentuado sem desigualar as notas; ler o compasso inteiro e pousar os dedos já.",
    12: "Estudar com tempo de metrónomo (como se faz com o Rode).",
    13: "Andante legato; portamento com valor nas mudanças de posição; fraseado.",
    14: "Cantabile: cor e proporção do som (adagio nobre).",
    15: "Como exercício diário: Ševčík Op. 2, Parte 2, secções III e IV (passagens por 2 e 3 cordas).",
    16: "Ponta do arco, grupos acentuados, forte; pelas modulações, convém memorizar.",
    17: "Adagio em cordas duplas; liga-se ao n.º 18 — os dois costumam estudar-se fora de ordem.",
    18: "Cordas duplas: como o Kreutzer n.º 12, estuda-se anos com proveito. Não começar sem preparação (Kreutzer).",
    19: "Spiccato leve no meio; com o crescendo, arco mais largo; corrida em staccato na ponta.",
    20: "Passagens de corda nas posições (4 cordas): leve na ponta, braço todo no mesmo plano, ler adiante.",
    21: "Legato leve na ponta; depois da 3.ª posição o polegar vai para debaixo do braço; afinação nas modulações.",
    22: "Adagio belíssimo, útil para as Sonatas de Bach; polegar bem por baixo do braço.",
    23: "Arcada frequente nos concertos: terço superior, pulso ondulante nas passagens de 2 cordas.",
    24: "Staccato curto; posições com o 4.º dedo à frente, polegar e 1.º dedo soltos; oitavas na metade superior.",
    25: "Fraseado e estilo; antes, escalas numa só corda (legato e posições); não carregar o arco nas posições altas.",
    26: "Staccato vivo no terço superior; pulso e antebraço livres.",
    27: "Não depressa: staccato leve no terço superior, arco sobre duas cordas; 2.ª posição logo.",
    28: "Legato corrido na ponta, arco sobre duas cordas; se não sair, estudar em acordes e no meio do arco.",
    29: "Cordas duplas: tema em legato puro, acompanhamento discreto; notas juntas quando escritas juntas.",
    30: "Preparar com Schradieck e Ševčík; staccato curto no terço superior ou martelé no meio.",
    31: "Arcadas variadas (staccato volante, spiccato, legato, grupos de 4, legato na ponta).",
    32: "Som cantado com acompanhamento (como Bach e Paganini); baixo sempre a tempo.",
    33: "Arco largo na parte superior, som ressonante; não diminuir a subir.",
    34: "Três arcadas possíveis; estudar à parte a passagem da 6.ª posição; uma mudança de cada vez.",
    35: "Cordas duplas: ler adiante, som cantado, tema à frente, dedos a cair juntos. Rever Kreutzer e Dont.",
    36: "Acordes/arpejos: rever os estudos de acordes de Kreutzer; Ševčík Op. 2 para o pulso; Schradieck.",
}

# ---- Dont Op. 37: página do PDF (verificada) + nota do próprio PDF
D37_PAG = {1: 2, 2: 4, 3: 5, 4: 6, 5: 7, 6: 8, 7: 9, 8: 10, 9: 12, 10: 13, 11: 14, 12: 16, 13: 18, 14: 20, 15: 22,
           16: 24, 17: 26, 18: 28, 19: 30, 20: 31, 21: 32, 22: 33, 23: 34, 24: 35}
D37_NOTA = {11: "Para praticar mordente e appoggiatura (nota do autor).",
            18: "Cordas duplas com arco marcado e destacado (nota do autor)."}


def licoes(pag, notas, fonte_nota, grupos=None):
    out = []
    for n, p in sorted(pag.items()):
        x = {"n": n, "pagina": p}
        if n in notas:
            x["nota"], x["fonte"] = notas[n], fonte_nota
        if grupos:
            x["grupo"] = next(g["nome"] for g in grupos if g["de"] <= n <= g["ate"])
        out.append(x)
    return out


# Ševčík Op. 1 — início de cada exercício: n.º -> (página do PDF, altura na página 0..1).
# Lido nos PDFs do HERMES (números impressos sobre a pauta), verificado à vista em 11/12/2026.
SV_B2 = {1: (1, .12), 2: (2, 0), 3: (2, .66), 4: (3, 0), 5: (4, 0), 6: (5, .34), 7: (7, .66), 8: (9, 0), 9: (11, 0),
         10: (12, 0), 11: (13, .37), 12: (15, 0), 13: (16, 0), 14: (17, .24), 15: (18, .19), 16: (19, 0), 17: (20, 0),
         18: (21, .74), 19: (23, 0), 20: (25, 0), 21: (26, .37), 22: (27, .39), 23: (28, 0), 24: (29, 0), 25: (29, .74),
         26: (30, .33), 27: (31, .62), 28: (33, 0), 29: (35, 0), 30: (36, .44), 31: (37, .49), 32: (38, .29),
         33: (39, .44), 34: (41, 0), 35: (42, 0), 36: (43, 0), 37: (44, .29), 38: (45, 0), 39: (46, 0), 40: (47, .29),
         41: (48, 0)}
SV_B2_G = [("2.ª posição", 1, 3), ("1.ª e 2.ª posições", 4, 6), ("Todas as tonalidades", 7, 7),
           ("Arpejos de acordes", 8, 8), ("Escala cromática", 9, 9), ("Cordas duplas em todas as tonalidades", 10, 10),
           ("Acordes", 11, 11), ("3.ª posição", 12, 15), ("1.ª e 3.ª posições", 16, 20), ("4.ª posição", 21, 23),
           ("1.ª e 4.ª posições", 24, 24), ("2.ª e 4.ª posições", 25, 29), ("5.ª posição", 30, 34),
           ("6.ª posição", 35, 38), ("7.ª posição", 39, 41)]
SV_B3 = {1: (1, .16), 2: (2, .49), 3: (5, 0), 4: (6, 0), 5: (7, 0), 6: (9, .71), 7: (12, .39), 8: (16, 0), 9: (17, 0),
         10: (21, 0), 11: (21, .79), 12: (23, .79), 13: (27, 0), 14: (28, 0)}
SV_B3_G = [("Escalas numa corda", 1, 1), ("Escalas em três oitavas", 2, 2), ("Arpejos numa corda", 3, 3),
           ("Arpejos em três oitavas", 4, 7), ("Escala cromática", 8, 8), ("Mudanças de posição", 9, 14)]
SV_B4 = {1: (1, .09), 2: (3, .41), 3: (6, .71), 4: (9, .81), 5: (13, 0), 6: (15, 0), 7: (17, 0), 8: (19, 0), 9: (21, 0),
         10: (21, .79), 11: (24, 0), 12: (26, .52), 13: (29, 0), 14: (29, .72), 15: (30, .41), 16: (31, .6), 17: (33, 0),
         18: (35, 0), 19: (36, 0), 20: (37, 0), 21: (39, 0), 22: (40, .37), 23: (41, 0)}
SV_B4_G = [("Oitavas", 1, 4), ("Terceiras", 5, 9), ("Sextas", 10, 11), ("Décimas e outras cordas duplas", 12, 18),
           ("Pizzicato da mão esquerda", 19, 20), ("Harmónicos", 21, 22), ("Escalas em harmónicos", 23, 23)]

# Dounis Op. 20 (Daily Dozen) — PDF do HERMES (15 pp.); n.º do exercício -> (página, altura)
DN_20 = {1: (5, .05), 2: (7, .05), 3: (8, .04), 4: (8, .57), 5: (9, .48), 6: (10, .04), 7: (12, .05), 8: (12, .59),
         9: (13, .05), 10: (13, .46), 11: (14, .05), 12: (15, .51)}
DN_20_G = [("Mão esquerda", 1, 6), ("Arco (sobre os dois temas da p. 11)", 7, 10), ("Som", 11, 11), ("Pizzicato da mão esquerda", 12, 12)]
DN_20_NOTA = {1: "Sem arco: posição «fácil» (A), «difícil» (B) e as duas em escalas (C).",
              2: "Dedos em forma e independentes; 6 variantes para o ritmo e o trilo (movimento vertical).",
              3: "Deslizar dos dedos (movimento horizontal): cromatismos e extensões.",
              4: "Terceiras; variante para oitavas dedilhadas.", 5: "Afinação.",
              6: "Mudanças de posição (A) e independência dos dedos nas mudanças (B).",
              7: "Talão do arco — 7 variantes sobre os temas de arco.", 8: "Meio do arco — 7 variantes.",
              9: "Ponta do arco — 7 variantes.", 10: "Arco inteiro — 7 variantes.",
              11: "Som: cantabile bonito (A) e som grande e forte (B).", 12: "Pizzicato da mão esquerda."}


def licoes_zona(mapa, grupos, n_paginas, notas=None):
    """Cada exercício vai do seu início até ao início do seguinte (página e altura)."""
    out, ns = [], sorted(mapa)
    for k, n in enumerate(ns):
        p, y0 = mapa[n]
        if k + 1 < len(ns):
            p2, y2 = mapa[ns[k + 1]]
            fim, y1 = (p2 - 1, 1) if y2 <= 0.06 else (p2, y2)
        else:
            fim, y1 = n_paginas, 1
        x = {"n": n, "pagina": p, "paginaFim": fim, "y0": y0, "y1": y1,
             "grupo": next(g[0] for g in grupos if g[1] <= n <= g[2])}
        if notas and n in notas:
            x["nota"] = notas[n]
        out.append(x)
    return out


METODOS = [
    {
        "id": "sevcik", "nome": "Ševčík", "base": True, "autor": "Otakar Ševčík (1852–1934)",
        "treina": "Mão esquerda (Op. 1: posições, mudanças, cordas duplas) e arco (Op. 2: golpes e variações). "
                  "1.ª rota de apoio da escola.",
        "livros": [
            {"titulo": "Op. 1, Livro 2 — posições 2 a 7 e mudanças", "pdf": "methods/Sevcik_Op1_Book2.pdf", "metodo": "SEVCIK_OP1_B2"},
            {"titulo": "Op. 1, Livro 3 — escalas numa corda, arpejos, cromática, mudanças", "pdf": "methods/Sevcik_Op1_Book3.pdf", "metodo": "SEVCIK_OP1_B3"},
            {"titulo": "Op. 1, Livro 4 — cordas duplas, harmónicos, pizzicato", "pdf": "methods/Sevcik_Op1_Book4.pdf", "metodo": "SEVCIK_OP1_B4"},
            {"titulo": "Op. 2, Parte 1 — escola do arco", "pdf": "methods/Sevcik_Op2_Part1.pdf", "metodo": "SEVCIK_OP2_P1"},
            {"titulo": "Op. 2, Parte 2 — escola do arco (passagens de corda)", "pdf": "methods/Sevcik_Op2_Part2.pdf"},
        ],
        "falta": "Op. 1 Livro 1 (1.ª posição), Op. 8 (mudanças) e Op. 9 (cordas duplas preparatórias) — PDF por juntar.",
        "como": [
            ["Um exercício por semana, devagar; no máximo cerca de 5 exercícios, 20–30 min por dia.", "vc_sev"],
            ["Op. 1 Livro 1 quando a 1.ª posição estiver firme; Livro 2 à medida que aprende as posições; "
             "desviar para Op. 8 (mudanças) e Op. 9 (cordas duplas) quando for preciso.", "strings_sev"],
            ["Não percorrer o livro às cegas: trabalhar famílias (posição, padrão, mudança, cordas duplas) e transferir para a música.", None],
            ["Op. 2: uma variação de arco de cada vez; aplicar logo ao estudo ou ao trecho.", None],
        ],
        "sequencia": "Op. 1: seguir a ordem do autor dentro de cada livro (Livro 2: 2.ª pos. → 1.ª–2.ª → 3.ª → 1.ª–3.ª → 1.ª–4.ª → 5.ª → 6.ª → 7.ª). "
                     "Livro 3 em paralelo com o Livro 2 (mudanças numa corda). Livro 4 quando as posições estiverem firmes. "
                     "Op. 2 ao lado do Op. 1, todos os dias, uma variação.",
        "seqFonte": "strings_sev",
        "licoesLivros": [
            {"livro": 0, "titulo": "Op. 1, Livro 2", "licoes": licoes_zona(SV_B2, SV_B2_G, 48)},
            {"livro": 1, "titulo": "Op. 1, Livro 3", "licoes": licoes_zona(SV_B3, SV_B3_G, 28)},
            {"livro": 2, "titulo": "Op. 1, Livro 4", "licoes": licoes_zona(SV_B4, SV_B4_G, 43)},
        ],
        "liga": [
            ["Kreutzer n.º 2 e 3", "As variantes de arco do n.º 2 são do tipo Op. 2.", "singer"],
            ["Fiorillo n.º 5 e 15", "Winn manda estudar o Op. 2 (Parte 2, secções III–IV no n.º 15).", "winn"],
            ["Dounis (mudanças)", "Op. 1 Livro 3 + Dounis: as duas bases da escola para mudança de posição.", "proposta"],
            ["Schradieck", "Schradieck (agilidade) + Op. 1 Livros 1–2 (afinação por posições) no mesmo dia.", "proposta"],
        ],
    },
    {
        "id": "dounis", "nome": "Dounis", "base": True, "autor": "Demetrius Constantine Dounis (1886–1954)",
        "treina": "Mão esquerda pelo «como se faz»: mudanças de posição (ligar as posições), independência dos dedos, "
                  "extensões; exercícios curtos e diários, para aquecer e para resolver problemas.",
        "livros": [{"titulo": "Op. 20 — The Violin Players' Daily Dozen (12 exercícios)", "pdf": "methods/Dounis_Op20_Daily_Dozen.pdf"}],
        "licoesLivros": [{"livro": 0, "titulo": "Op. 20 — Daily Dozen", "licoes": licoes_zona(DN_20, DN_20_G, 15, DN_20_NOTA)}],
        "falta": "Faltam o Op. 12 «The Artist's Technique of Violin Playing» (1921) e o Op. 36 «Change of Position Studies» (1947) "
                 "(IMSLP, domínio público).",
        "fonteFalta": "imslp_dounis",
        "como": [
            ["Regras do próprio livro: conforto absoluto; nos exercícios de dedos vigiar o arco e nos de arco a mão esquerda; "
             "acentuar as notas fracas; igualdade acima de tudo; ouvir com a máxima atenção.", "dounis_op20"],
            ["Mão esquerda: cotovelo bem debaixo do violino; esquecer o polegar; dedos elásticos sem bater, deixando os anteriores na corda; "
             "nas mudanças, atenção ao dedo-guia.", "dounis_op20"],
            ["Arco: liberdade; todas as articulações elásticas; segurar o arco em equilíbrio; acentuar o arco para cima; "
             "arredondar mudanças de corda e de arco.", "dounis_op20"],
            ["Abrir o estudo com os exercícios de mudança de posição, antes das escalas.", "collins"],
            ["Ideia central (Op. 12): todo o mecanismo da mudança está em saber ligar as posições.", "wiki_dounis"],
            ["Daily Dozen: exercícios de mudança aos pares (A)/(B), alternados, devagar e com som forte.", "vc_dounis"],
            ["Parar ao primeiro sinal de tensão; repartir os exercícios pela semana em vez de os fazer todos no mesmo dia.", "vc_dounis"],
        ],
        "sequencia": "Op. 20: os 12 exercícios pela ordem do livro, uma variante por dia nos exercícios de arco (7–10), "
                     "repartidos pela semana. Op. 36 e Op. 12 quando chegarem.",
        "seqFonte": "proposta",
        "liga": [
            ["Paganini (trechos com mudanças)", "Indicar Dounis ao lado do Ševčík em cada trecho com mudanças de posição.", "proposta"],
            ["Ševčík Op. 1 Livro 3", "Mesma família (mudanças numa corda).", "proposta"],
            ["Kreutzer n.º 11", "Estudo de mudanças (nota do editor: deslizar leve e rápido).", "proposta"],
        ],
    },
    {
        "id": "kreutzer", "nome": "Kreutzer — 42 Estudos", "autor": "Rodolphe Kreutzer (1766–1831), ed. E. Singer",
        "treina": "O estudo «de base» do violino: arcadas, posições, trilos e cordas duplas.",
        "livros": [{"titulo": "42 Estudos (ed. Singer, Schirmer)", "pdf": "methods/Kreutzer_42_Estudos_Singer.pdf"}],
        "como": [
            ["Não há ordem oficial; o mais comum é começar pelo n.º 2.", "vc_k2"],
            ["Estudar por grupos: fundamentais 1–14, trilos 15–22, elaboração 23–31, polifonia 32–42.", "vc_kgr"],
            ["Seguir as arcadas e notas do editor (Singer) escritas em cada estudo.", "singer"],
            ["Antes do Kreutzer, o Dont Op. 37 prepara (é escrito para isso).", "dont37"],
        ],
        "sequencia": "Começar no n.º 2 → 3 (mesmas arcadas) → 4 … e seguir dentro do grupo; o professor decide quando entra o n.º 1 "
                     "(Adagio de notas longas) e quando saltar de grupo.",
        "seqFonte": "vc_k2",
        "grupos": K_GRUPOS,
        "licoes": [dict(x, **K_ZONA[x["n"]]) for x in licoes(K_PAG, K_NOTA, "singer", K_GRUPOS)],
        "liga": [
            ["Dont Op. 37", "Exercícios preparatórios escritos para o Kreutzer.", "dont37"],
            ["Fiorillo", "Vem depois do Kreutzer; Fiorillo 18 ↔ Kreutzer 12 (cordas duplas); Fiorillo 8 ↔ Kreutzer 2.", "winn"],
            ["Ševčík Op. 2", "Variantes de arco para os estudos 2–7.", "singer"],
        ],
    },
    {
        "id": "fiorillo", "nome": "Fiorillo — 36 Estudos", "autor": "Federigo Fiorillo (1755–1823), ed. E. Kross",
        "treina": "Posições altas, cordas duplas, trilos, oitavas e décimas; estilo e som (adágios).",
        "livros": [{"titulo": "36 Estudos (ed. Kross, Carl Fischer)", "pdf": "methods/Fiorillo_36_Estudos_Kross.pdf"}],
        "como": [
            ["Manter os dedos pousados (linhas pontilhadas da edição); o 1.º dedo serve de «sela» nas posições.", "kross"],
            ["Nas mudanças, o dedo-guia desliza ao mesmo tempo.", "kross"],
            ["Saber arcadas antes do Fiorillo (Kreutzer, Ševčík); o conteúdo do estudo manda.", "winn"],
            ["Os estudos ligam-se uns aos outros; 17 e 18 costumam sair da ordem.", "winn"],
        ],
        "sequencia": "Depois do Kreutzer. Ordem numérica com o conselho de Winn para cada estudo; cordas duplas (17–18, 29, 35) só com preparação.",
        "seqFonte": "progressao",
        "licoes": [dict(x, **F_ZONA[x["n"]]) for x in licoes(F_PAG, F_NOTA, "winn")],
        "liga": [
            ["Ševčík Op. 2", "Fiorillo 5 e 15 (Parte 2, secções III–IV).", "winn"],
            ["Kreutzer", "Fiorillo 8 ↔ Kreutzer 2; Fiorillo 18 ↔ Kreutzer 12; 35–36 rever cordas duplas e acordes de Kreutzer.", "winn"],
            ["Schradieck", "Preparação do Fiorillo 30 e 36.", "winn"],
        ],
    },
    {
        "id": "dont", "nome": "Dont — Op. 37 e Op. 35", "autor": "Jakob Dont (1815–1888)",
        "treina": "Op. 37: preparação para Kreutzer e Rode. Op. 35: estudos avançados, ponte para Paganini.",
        "livros": [{"titulo": "Op. 37 — 24 exercícios preparatórios", "pdf": "methods/Dont_Op37.pdf"},
                   {"titulo": "Op. 35 — 24 estudos e caprichos", "pdf": "methods/Dont_Op35.pdf"}],
        "como": [
            ["Op. 37 antes do Kreutzer: foi escrito como introdução aos estudos de Kreutzer e Rode.", "henle"],
            ["As notas marcadas com «o» indicam onde pousar um dedo de preparação.", "dont37"],
            ["Op. 35: a técnica de cada estudo, e não a numeração, decide a ordem.", "kaplunas"],
        ],
        "sequencia": "Op. 37 pela ordem do livro, ao lado do Kreutzer. Op. 35 depois do Rode (ordem sugerida na tese de Kaplunas — PENDENTE de leitura).",
        "seqFonte": "progressao",
        "licoes": licoes(D37_PAG, D37_NOTA, "dont37"),
        "licoesTitulo": "Op. 37",
        "liga": [["Kreutzer", "Op. 37 prepara o Kreutzer; casar cada um pelo tipo de técnica (PENDENTE).", "henle"]],
    },
    {
        "id": "schradieck", "nome": "Schradieck — Escola da técnica", "autor": "Henry Schradieck (1846–1918)",
        "treina": "Agilidade e independência dos dedos da mão esquerda, nas várias posições.",
        "livros": [{"titulo": "Livro 1 — exercícios para a agilidade nas posições", "pdf": "methods/Schradieck_Tecnica_Livro1.pdf"}],
        "como": [
            ["Não é para «acabar o livro» nem tocar depressa: misturar e variar os exercícios.", "schr_vs"],
            ["Tempo controlado e atenção a cada repetição (proposta HERMES: metrónomo lento, dedos a cair e a levantar ao mesmo tempo).", "proposta"],
        ],
        "sequencia": "Livro 1 pela ordem; páginas de cada exercício PENDENTES.",
        "seqFonte": None,
        "liga": [
            ["Ševčík Op. 1", "Schradieck (agilidade) + Ševčík (afinação por posições).", "proposta"],
            ["Fiorillo 30 e 36", "Winn usa Schradieck como preparação.", "winn"],
        ],
    },
    {
        "id": "flesch", "nome": "Flesch — Sistema de escalas", "autor": "Carl Flesch (1873–1944)",
        "treina": "Escalas e arpejos completos em todas as tonalidades, cordas duplas e harmónicos.",
        "livros": [],
        "falta": "PDF por juntar (está no IMSLP, atrás do aviso do site).", "fonteFalta": "imslp_flesch",
        "como": [["Flesch diz o que estudar; Galamian, como (variar ritmos, arcadas, velocidades e dinâmicas).", "flesch_gal"],
                 ["Começar as escalas com arcos lentos, à procura de um som são; uma tonalidade por dia.", None]],
        "sequencia": "Uma tonalidade por dia (a da obra que está a estudar, quando houver).",
        "seqFonte": None,
        "liga": [["Galamian", "Os ritmos e arcadas do Galamian aplicam-se às escalas do Flesch.", "flesch_gal"]],
    },
    {
        "id": "galamian", "nome": "Galamian", "autor": "Ivan Galamian (1903–1981)",
        "treina": "Princípios de estudo (mente → músculo), escalas com padrões de ritmo e arco.",
        "livros": [],
        "falta": "Livros com direitos de autor: não podem entrar no HERMES. Se o Bruno tiver o livro, junta-o para uso pessoal.",
        "como": [["Usar os padrões de ritmo e arco do Galamian sobre escalas (Flesch) e estudos.", "flesch_gal"]],
        "sequencia": "Sem PDF — PENDENTE.", "seqFonte": None, "liga": [],
    },
]


# Combinações lição a lição: só entram pares com fonte (Winn cita os números exactos do Kreutzer
# para cada estudo do Fiorillo). O Ševčík só entra quando há um exercício exacto que faz o mesmo
# trabalho — isso é «proposta» do HERMES; quando não há, fica PENDENTE (não se inventa).
# zona: página inicial/final no PDF e, quando a lição partilha a página, a faixa vertical (fracções).
K_PDF = "methods/Kreutzer_42_Estudos_Singer.pdf"
F_PDF = "methods/Fiorillo_36_Estudos_Kross.pdf"
S2_PDF = "methods/Sevcik_Op2_Part2.pdf"


def lk(n):
    z = K_ZONA[n]
    return {"metodo": "kreutzer", "titulo": f"Kreutzer n.º {n}", "pdf": K_PDF, "pagina": z["pagina"],
            "paginaFim": z["paginaFim"], "y0": z["y0"], "y1": z["y1"]}


def lf(n):
    z = F_ZONA[n]
    return {"metodo": "fiorillo", "titulo": f"Fiorillo n.º {n}", "pdf": F_PDF, "pagina": z["pagina"],
            "paginaFim": z["paginaFim"], "y0": z["y0"], "y1": z["y1"]}


def ls(n, pag, fim, nome):
    return {"metodo": "sevcik", "titulo": f"Ševčík Op. 2 n.º {n}", "sub": nome, "pdf": S2_PDF, "pagina": pag, "paginaFim": fim}


SV_PDF = {2: ("methods/Sevcik_Op1_Book2.pdf", SV_B2, SV_B2_G, 48), 3: ("methods/Sevcik_Op1_Book3.pdf", SV_B3, SV_B3_G, 28),
          4: ("methods/Sevcik_Op1_Book4.pdf", SV_B4, SV_B4_G, 43)}


def lsv(livro, n):
    pdf, mapa, grupos, npag = SV_PDF[livro]
    z = next(x for x in licoes_zona(mapa, grupos, npag) if x["n"] == n)
    return {"metodo": "sevcik", "titulo": f"Ševčík Op. 1 L.{livro} n.º {n}", "sub": z["grupo"], "pdf": pdf,
            "pagina": z["pagina"], "paginaFim": z["paginaFim"], "y0": z["y0"], "y1": z["y1"]}



def ld(n):
    z = next(x for x in licoes_zona(DN_20, DN_20_G, 15) if x["n"] == n)
    return {"metodo": "dounis", "titulo": f"Dounis Op. 20 n.º {n}", "sub": DN_20_NOTA[n].split(" — ")[0].rstrip("."),
            "pdf": "methods/Dounis_Op20_Daily_Dozen.pdf", "pagina": z["pagina"], "paginaFim": z["paginaFim"],
            "y0": z["y0"], "y1": z["y1"]}


COMBINACOES = [
    {"id": "arco_semicolcheias", "titulo": "Arco — semicolcheias com variantes de arcada",
     "licoes": [
         dict(lk(2), porque="Base do dia: as variantes de arco do editor (arco inteiro, talão, ponta, metade, staccato, saltado).", fonte="singer"),
         dict(lf(1), porque="Winn manda estudar o Fiorillo 1 junto com o Kreutzer 2 a 4 notas ligadas, na ponta, no meio e no talão.", fonte="winn"),
         dict(ls(17, 15, 19, "semicolcheias em 4/4, 131 arcadas"), porque="Mesma figura (semicolcheias em 4/4) e o mesmo trabalho de variantes de arco; Singer diz que as variantes do Kreutzer 2 são do tipo do Op. 2.", fonte="proposta"),
     ]},
    {"id": "som_lento", "titulo": "Som — arco lento e cantabile",
     "licoes": [
         dict(lf(8), porque="Largo: som e vibrato.", fonte="winn"),
         dict(lk(2), porque="Winn volta a chamar o Kreutzer 2 ao estudar o Fiorillo 8 (com escalas lentas, crescendo e diminuendo em cada nota).", fonte="winn"),
         dict(ls(20, 24, 24, "notas longas, arco do talão à ponta"), porque="Notas longas e retenção do arco: o mesmo trabalho de som, isolado.", fonte="proposta"),
         dict(ld(11), porque="Exercício de som do Dounis: cantabile (A) e som grande (B).", fonte="proposta"),
     ]},
    {"id": "arco_zonas", "titulo": "Arco por zonas — talão, meio, ponta e arco inteiro",
     "licoes": [
         dict(lk(2), porque="O editor manda tocar o n.º 2 com o arco inteiro, no talão, na ponta e na metade.", fonte="singer"),
         dict(ld(7), porque="Talão do arco: 7 variantes sobre os temas de arco do Dounis.", fonte="proposta"),
         dict(ld(8), porque="Meio do arco.", fonte="proposta"),
         dict(ld(9), porque="Ponta do arco.", fonte="proposta"),
         dict(ld(10), porque="Arco inteiro.", fonte="proposta"),
     ]},
    {"id": "terceiras", "titulo": "Terceiras (cordas duplas)",
     "licoes": [
         dict(ld(4), porque="Exercício de terceiras do Dounis (e variante de oitavas dedilhadas).", fonte="proposta"),
         dict(lsv(4, 5), porque="Ševčík: o primeiro exercício de terceiras do Livro 4.", fonte="proposta"),
     ]},
    {"id": "legato_pontas", "titulo": "Legato e mudanças de corda com o pulso",
     "licoes": [
         dict(lf(20), porque="Cordas duplas e legato com o pulso nas mudanças de corda.", fonte="winn"),
         dict(lk(8), porque="Winn: se o legato não sair, rever o Kreutzer 8 em grupos de 2 notas na ponta do arco.", fonte="winn"),
     ],
     "pendente": "Ševčík: Winn indica o «4000 Bowings», secções IV e V, numa edição antiga cuja numeração não bate com o Op. 2 que temos — PENDENTE até confirmar o exercício exacto."},
    {"id": "arpejos", "titulo": "Arpejos — mão esquerda e posições",
     "licoes": [
         dict(lf(33), porque="Arpejos com arco largo no terço superior.", fonte="winn"),
         dict(lk(12), porque="Winn: se os arpejos do Fiorillo 33 custarem, rever o Kreutzer 12.", fonte="winn"),
         dict(lsv(3, 4), porque="Arpejos em três oitavas: a mão esquerda e as mudanças dos arpejos, isoladas.", fonte="proposta"),
     ]},
    {"id": "mudancas", "titulo": "Mudanças de posição",
     "licoes": [
         dict(lk(11), porque="Estudo de mudanças de posição; o editor pede o deslizar leve e rápido.", fonte="singer"),
         dict(lsv(3, 9), porque="Exercícios de mudança de posição (título do próprio Ševčík): o mesmo movimento, isolado.", fonte="proposta"),
         dict(lsv(3, 1), porque="Escalas numa corda: mudanças pela corda toda, com afinação.", fonte="proposta"),
         dict(ld(6), porque="Mudanças do Dounis (A) e independência dos dedos nas mudanças (B); os exercícios de mudança abrem o estudo.", fonte="collins"),
     ]},
]


def main():
    data = {"versao": "2026-12-11", "principio": "A base da escola é Ševčík + Dounis. Cada indicação traz a fonte; "
            "«proposta» = plano do HERMES, a validar com o professor.", "fontes": FONTES, "metodos": METODOS,
            "combinacoes": COMBINACOES}
    out = ROOT / "08_DADOS" / "metodos_guia.json"
    out.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(out, sum(len(m.get("licoes", [])) for m in METODOS), "lições")


if __name__ == "__main__":
    main()
