/**
 * HERMES Violin Lab v4.10 - Repertoire Database
 * Excertos famosos mapeados por tonalidade (do Iniciante ao Solista).
 * Cobre todas as 12 tonalidades sem fallbacks genricos de "Cano Folk".
 */

const repertoireDb = {
    "G": [
        {
            "id": "repertoire_g_iniciante",
            "composer": "Antonio Vivaldi",
            "obra": "Concerto em Sol Maior RV 310 (Mov. 1)",
            "level": "Iniciante",
            "dificuldade": "Arco detach rpido, foco na corda R e L.",
            "notes": ["D5", "D5", "B4", "B4", "G4", "G4", "D4", "D4", "E4", "F#4", "G4", "A4", "B4", "C5", "D5", "D5"]
        },
        {
            "id": "repertoire_g_intermedio",
            "composer": "J.S. Bach",
            "obra": "Minueto em Sol Maior (Suzuki Livro 1)",
            "level": "Intermdio",
            "dificuldade": "Fraseado clssico, saltos de 3 e 4.",
            "notes": ["D5", "G4", "A4", "B4", "C5", "D5", "G4", "G4", "E5", "C5", "D5", "E5", "F#5", "G5", "G4", "G4"]
        },
        {
            "id": "repertoire_g_avancado",
            "composer": "W.A. Mozart",
            "obra": "Concerto para Violino n 3 em Sol Maior K.216",
            "level": "Avanado",
            "dificuldade": "Mudana de posio suave (1 a 3) e brilho clssico.",
            "notes": ["D5", "B4", "G4", "D4", "B3", "G3", "D4", "F#4", "A4", "C5", "E5", "D5"]
        },
        {
            "id": "repertoire_g_solista",
            "composer": "J.S. Bach",
            "obra": "Sonata n1 em Sol Menor BWV 1001 (Adagio)",
            "level": "Solista",
            "dificuldade": "Estilo menor expressivo, arpejos dramticos e afinao densa.",
            "notes": ["G3", "Bb3", "D4", "G4", "Bb4", "A4", "G4", "F#4", "G4", "D4", "Bb3", "G3"]
        }
    ],
    "Ab": [
        {
            "id": "repertoire_ab_iniciante",
            "composer": "Franz Schubert",
            "obra": "Heidenrslein Op. 3 No. 3 (L Bemol)",
            "level": "Iniciante",
            "dificuldade": "Uso preciso do 1 dedo baixo nas cordas L e Mi em quatro bemis.",
            "notes": ["Eb4", "Ab4", "C5", "Bb4", "Ab4", "Eb4", "F4", "F4", "Bb4", "Ab4", "G4", "Ab4"]
        },
        {
            "id": "repertoire_ab_intermedio",
            "composer": "Franz Schubert",
            "obra": "Ave Maria em L Bemol Maior",
            "level": "Intermdio",
            "dificuldade": "Controle de sustentao de arco legato longo e vibrato quente.",
            "notes": ["C5", "Db5", "Eb5", "Eb5", "F5", "Eb5", "C5", "Ab4", "Bb4", "C5", "Ab4"]
        },
        {
            "id": "repertoire_ab_avancado",
            "composer": "Federigo Fiorillo",
            "obra": "Estudo N 3 em L Bemol Maior",
            "level": "Avanado",
            "dificuldade": "Dedilhado gil e mudanas de posies rpidas na escala de L Bemol.",
            "notes": ["Ab4", "C5", "Eb5", "Ab5", "G5", "Eb5", "C5", "Bb4", "Ab4", "Eb4", "C4", "Ab3"]
        },
        {
            "id": "repertoire_ab_solista",
            "composer": "Max Bruch",
            "obra": "Concerto em Sol Menor Op.26 (Adagio em L Bemol)",
            "level": "Solista",
            "dificuldade": "Fraseado lrico extremamente expressivo e shifts de posio amplos.",
            "notes": ["Eb4", "C5", "Bb4", "Ab4", "G4", "Ab4", "Bb4", "C5", "Eb5", "Db5", "C5", "Bb4"]
        }
    ],
    "A": [
        {
            "id": "repertoire_a_iniciante",
            "composer": "J.S. Bach",
            "obra": "Gavotte em L Menor (Suzuki Livro 2)",
            "level": "Iniciante",
            "dificuldade": "Ritmo sincopado em L Menor.",
            "notes": ["A4", "B4", "C5", "A4", "E5", "D5", "C5", "B4", "A4", "B4", "C5", "A4"]
        },
        {
            "id": "repertoire_a_intermedio",
            "composer": "Antonio Vivaldi",
            "obra": "Concerto em L Menor RV 356 (Mov. 1)",
            "level": "Intermdio",
            "dificuldade": "Arco detach enrgico e passagens rpidas na 1 posio.",
            "notes": ["A4", "E5", "C5", "A4", "B4", "E4", "G#4", "B4", "C5", "D5", "E5", "A4"]
        },
        {
            "id": "repertoire_a_avancado",
            "composer": "J.S. Bach",
            "obra": "Concerto para Violino em L Menor BWV 1041",
            "level": "Avanado",
            "dificuldade": "Semicolcheias contnuas, exige controle de dinmica e afinao de semitons.",
            "notes": ["E5", "D5", "C5", "B4", "A4", "G#4", "A4", "E4", "F#4", "G#4", "A4", "B4"]
        },
        {
            "id": "repertoire_a_solista",
            "composer": "Niccol Paganini",
            "obra": "24 Caprichos Op. 1: Capricho N 24",
            "level": "Solista",
            "dificuldade": "Variaes rpidas em cordas duplas, dedilhado gil e saltos de oitava.",
            "notes": ["A4", "C5-E5", "B4", "D5-F5", "C5-E5", "A5", "G#5-B5", "E5", "A4", "C5-E5", "B4", "D5-F5", "C5-E5", "A4"]
        }
    ],
    "Bb": [
        {
            "id": "repertoire_bb_iniciante",
            "composer": "Shinichi Suzuki",
            "obra": "Cano do Vento em Si Bemol Maior",
            "level": "Iniciante",
            "dificuldade": "Posio do 2 dedo colado no 1 nas cordas L e Mi.",
            "notes": ["F4", "F4", "D5", "D5", "C5", "Bb4", "F4", "G4", "A4", "Bb4", "Bb4"]
        },
        {
            "id": "repertoire_bb_intermedio",
            "composer": "Carl Bohm",
            "obra": "Sarabande em Si Bemol (Op. 314 No. 3)",
            "level": "Intermdio",
            "dificuldade": "Ritmo pontuado barroco, controle de peso do arco no calcanhar.",
            "notes": ["Bb4", "D5", "C5", "Bb4", "A4", "G4", "F4", "D4", "Eb4", "F4", "Bb4"]
        },
        {
            "id": "repertoire_bb_avancado",
            "composer": "W.A. Mozart",
            "obra": "Concerto n 1 em Si Bemol Maior K.207",
            "level": "Avanado",
            "dificuldade": "Leveza clssica e arpejos brilhantes em Si Bemol.",
            "notes": ["Bb4", "D5", "F5", "Bb5", "A5", "F5", "D5", "Bb4", "C5", "Eb5", "G5", "F5"]
        },
        {
            "id": "repertoire_bb_solista",
            "composer": "J.S. Bach",
            "obra": "Sonata n 1: Siciliana em Si Bemol",
            "level": "Solista",
            "dificuldade": "Cantabile em ritmo 6/8 pontuado com acordes polifnicos de 3 vozes.",
            "notes": ["F4-Bb4-D5", "D5", "Eb5", "F5", "D5", "Bb4", "G4-C5-Eb5", "Eb5", "D5", "C5"]
        }
    ],
    "B": [
        {
            "id": "repertoire_b_iniciante",
            "composer": "Tradicional",
            "obra": "Brilha Brilha Estrelinha em Si Maior",
            "level": "Iniciante",
            "dificuldade": "5 sustenidos na armadura. Foco no 1 dedo alto (A#) e 3 dedo (D#).",
            "notes": ["B4", "B4", "F#5", "F#5", "G#5", "G#5", "F#5", "E5", "E5", "D#5", "D#5", "C#5", "C#5", "B4"]
        },
        {
            "id": "repertoire_b_intermedio",
            "composer": "Niccol Paganini",
            "obra": "Carneval de Veneza (Variao em Si Maior)",
            "level": "Intermdio",
            "dificuldade": "Arco saltitado leve (spiccato) e saltos de corda rpidos.",
            "notes": ["F#4", "B4", "D#5", "C#5", "B4", "A#4", "F#4", "B4", "D#5", "C#5", "B4", "A#4"]
        },
        {
            "id": "repertoire_b_avancado",
            "composer": "Rodolphe Kreutzer",
            "obra": "Estudo N 28 em Si Maior",
            "level": "Avanado",
            "dificuldade": "Semicolcheias contnuas com cruzamentos de cordas rpidos.",
            "notes": ["B4", "D#5", "F#5", "B5", "A#5", "F#5", "D#5", "B4", "C#5", "E5", "G#5", "F#5"]
        },
        {
            "id": "repertoire_b_solista",
            "composer": "Camille Saint-Sans",
            "obra": "Concerto n 3 em Si Menor Op. 61 (Mov. 1)",
            "level": "Solista",
            "dificuldade": "Dramaticidade romntica e passagens na corda Sol solene.",
            "notes": ["B3", "D4", "F#4", "B4", "D5", "C#5", "B4", "A#4", "B4", "F#4", "D4", "B3"]
        }
    ],
    "C": [
        {
            "id": "repertoire_c_iniciante",
            "composer": "Tradicional",
            "obra": "Cano Perptua em D Maior",
            "level": "Iniciante",
            "dificuldade": "Controle dos semitons naturais E-F e B-C sem acidentais.",
            "notes": ["C4", "E4", "G4", "C5", "B4", "A4", "G4", "F4", "E4", "D4", "C4"]
        },
        {
            "id": "repertoire_c_intermedio",
            "composer": "Joseph-Hector Fiocco",
            "obra": "Allegro em D Maior (Transposto)",
            "level": "Intermdio",
            "dificuldade": "Arco detach rpido e contnuo com saltos de corda.",
            "notes": ["C5", "G4", "E4", "C4", "D4", "E4", "F4", "G4", "A4", "B4", "C5", "G4", "E4", "C4"]
        },
        {
            "id": "repertoire_c_avancado",
            "composer": "Dmitry Kabalevsky",
            "obra": "Concerto em D Maior Op. 48 (Mov. 1)",
            "level": "Avanado",
            "dificuldade": "Ritmo enrgico do sculo XX, passagens na 1 e 3 posies.",
            "notes": ["C5", "C5", "D5", "C5", "B4", "A4", "G4", "A4", "B4", "C5", "D5", "E5", "C5"]
        },
        {
            "id": "repertoire_c_solista",
            "composer": "J.S. Bach",
            "obra": "Sonata n 3 em D Maior BWV 1005 (Adagio)",
            "level": "Solista",
            "dificuldade": "Construo de acordes densos e conduo de vozes polifnicas complexas.",
            "notes": ["C4-G4-E5", "F4-A4-D5", "E4-G4-C5", "F4-C5-A5", "G4-D5-B5", "E4-G4-C5"]
        }
    ],
    "C#": [
        {
            "id": "repertoire_cs_iniciante",
            "composer": "Tradicional",
            "obra": "Cantiga de Ninar em D Sustenido",
            "level": "Iniciante",
            "dificuldade": "Afinar o 3 dedo alto nas cordas R e L com sustenidos altos.",
            "notes": ["C#4", "E#4", "G#4", "C#5", "B4", "G#4", "A#4", "G#4", "E#4", "D#4", "C#4"]
        },
        {
            "id": "repertoire_cs_intermedio",
            "composer": "Antonio Vivaldi",
            "obra": "Concerto Outono: Adagio em D Sustenido Menor",
            "level": "Intermdio",
            "dificuldade": "Sustentao de arco e vibrato expressivo em tom menor melanclico.",
            "notes": ["G#4", "C#5", "D#5", "E5", "D#5", "C#5", "B#4", "C#5", "D#5", "G#4"]
        },
        {
            "id": "repertoire_cs_avancado",
            "composer": "Charles Dancla",
            "obra": "Estudo Op. 73 N 8 (D Sustenido Menor)",
            "level": "Avanado",
            "dificuldade": "Mudana posicional rpida e saltos de corda sob a escala menor harmnica.",
            "notes": ["C#4", "E4", "G#4", "C#5", "D#5", "E5", "G#5", "F#5", "D#5", "B#4", "C#5"]
        },
        {
            "id": "repertoire_cs_solista",
            "composer": "Jean Sibelius",
            "obra": "Concerto em R Menor: Mov. 1 (Tema em C# Menor)",
            "level": "Solista",
            "dificuldade": "Expressividade fria nrdica, timbre denso e afinao estreita de semitons.",
            "notes": ["G#3", "C#4", "E4", "F#4", "G#4", "A4", "F#4", "E4", "D#4", "C#4", "B#3", "C#4"]
        }
    ],
    "D": [
        {
            "id": "repertoire_d_iniciante",
            "composer": "J.S. Bach",
            "obra": "Musette em R Maior (Suzuki Livro 2)",
            "level": "Iniciante",
            "dificuldade": "Golpes de arco limpos, notas repetidas em staccato.",
            "notes": ["D5", "A4", "F#4", "D4", "A4", "D5", "F#5", "D5", "G5", "F#5", "E5", "D5", "A4", "C#5", "D5", "D5"]
        },
        {
            "id": "repertoire_d_intermedio",
            "composer": "G.F. Handel",
            "obra": "Sonata em R Maior HWV 371 (Adagio)",
            "level": "Intermdio",
            "dificuldade": "Estilo cantabile expressivo com ligaduras longas.",
            "notes": ["A4", "D5", "F#5", "A5", "G5", "F#5", "E5", "D5", "C#5", "D5", "E5", "A4"]
        },
        {
            "id": "repertoire_d_avancado",
            "composer": "W.A. Mozart",
            "obra": "Concerto para Violino n 4 em R Maior K.218",
            "level": "Avanado",
            "dificuldade": "Introduo marcial brilhante, staccato e posies altas.",
            "notes": ["D4", "F#4", "A4", "D5", "F#5", "D5", "A4", "F#4", "D4", "A4", "D5", "F#5"]
        },
        {
            "id": "repertoire_d_solista",
            "composer": "L. van Beethoven",
            "obra": "Concerto para Violino em R Maior Op.61",
            "level": "Solista",
            "dificuldade": "Tema lrico solene, exige pureza de timbre na corda L e Mi.",
            "notes": ["F#4", "G4", "A4", "D5", "F#5", "E5", "D5", "C#5", "B4", "A4", "G4", "F#4"]
        }
    ],
    "Eb": [
        {
            "id": "repertoire_eb_iniciante",
            "composer": "Tradicional",
            "obra": "Cano de Ninar em Mi Bemol",
            "level": "Iniciante",
            "dificuldade": "Afinao estvel com 3 bemis. Uso do 1 dedo baixo (Eb4, Bb4).",
            "notes": ["Eb4", "Eb4", "G4", "Bb4", "Ab4", "G4", "F4", "Bb4", "G4", "F4", "Eb4"]
        },
        {
            "id": "repertoire_eb_intermedio",
            "composer": "W.A. Mozart",
            "obra": "Sonata em Mi Bemol K.302 (Rondeau)",
            "level": "Intermdio",
            "dificuldade": "Articulao clssica limpa e leveza nos saltos de corda.",
            "notes": ["G4", "Bb4", "Eb5", "G5", "F5", "D5", "Eb5", "C5", "Bb4", "Ab4", "G4"]
        },
        {
            "id": "repertoire_eb_avancado",
            "composer": "W.A. Mozart",
            "obra": "Sinfonia Concertante K.364 (Allegro)",
            "level": "Avanado",
            "dificuldade": "Estilo majestoso clssico e cordas duplas expressivas.",
            "notes": ["Eb4-Bb4", "G4-Eb5", "Bb4-G5", "Eb5-Eb6", "D5-F5", "Bb4-D5", "Eb5"]
        },
        {
            "id": "repertoire_eb_solista",
            "composer": "Richard Strauss",
            "obra": "Sonata em Mi Bemol Op.18 (Mov. 1)",
            "level": "Solista",
            "dificuldade": "Grandes saltos de oitava, expressividade lrica monumental romntica.",
            "notes": ["Eb4", "Bb4", "Eb5", "G5", "Bb5", "Eb6", "D6", "C6", "Bb5", "Ab5", "G5", "F5", "Eb5"]
        }
    ],
    "E": [
        {
            "id": "repertoire_e_iniciante",
            "composer": "Shinichi Suzuki",
            "obra": "Rigadoon em Mi Maior",
            "level": "Iniciante",
            "dificuldade": "Foco no 3 dedo alto nas cordas R e L com quatro sustenidos.",
            "notes": ["E4", "E4", "B4", "B4", "C#5", "D#5", "E5", "B4", "A4", "G#4", "F#4", "E4"]
        },
        {
            "id": "repertoire_e_intermedio",
            "composer": "J.S. Bach",
            "obra": "Partita n 3: Gavotte en Rondeau BWV 1006",
            "level": "Intermdio",
            "dificuldade": "Dana barroca alegre com fraseado articulado e saltitante.",
            "notes": ["B4", "E5", "F#5", "G#5", "A5", "B5", "G#5", "E5", "F#5", "D#5", "E5"]
        },
        {
            "id": "repertoire_e_avancado",
            "composer": "J.S. Bach",
            "obra": "Concerto em Mi Maior BWV 1042 (Mov. 1)",
            "level": "Avanado",
            "dificuldade": "Acordes enrgicos no incio e passagens rpidas com shifts.",
            "notes": ["E4-B4-G#5", "E4-B4-G#5", "E4-B4-G#5", "F#5", "G#5", "A5", "B5", "C#6", "B5"]
        },
        {
            "id": "repertoire_e_solista",
            "composer": "Felix Mendelssohn",
            "obra": "Concerto em Mi Menor Op.64 (Mov. 1)",
            "level": "Solista",
            "dificuldade": "Mximo virtuosismo romntico, arpejos fluidos e afinao lrica em mi menor.",
            "notes": ["B4", "G5", "F#5", "E5", "D#5", "E5", "F#5", "G5", "B5", "A5", "G5", "F#5", "E5"]
        }
    ],
    "F": [
        {
            "id": "repertoire_f_iniciante",
            "composer": "Tradicional",
            "obra": "Brilha Brilha Estrelinha em F Maior",
            "level": "Iniciante",
            "dificuldade": "Semitom colado 1 e 2 dedo na corda L (Si Bemol).",
            "notes": ["F4", "F4", "C5", "C5", "D5", "D5", "C5", "Bb4", "Bb4", "A4", "A4", "G4", "G4", "F4"]
        },
        {
            "id": "repertoire_f_intermedio",
            "composer": "Antonio Vivaldi",
            "obra": "Concerto Outono RV 293 (Allegro em F)",
            "level": "Intermdio",
            "dificuldade": "Ritmo pontuado alegre e dtach no meio do arco.",
            "notes": ["F4", "A4", "C5", "C5", "D5", "C5", "Bb4", "A4", "G4", "F4", "C5", "F4"]
        },
        {
            "id": "repertoire_f_avancado",
            "composer": "L. van Beethoven",
            "obra": "Sonata 'Primavera' Op. 24 (Mov. 1 em F)",
            "level": "Avanado",
            "dificuldade": "Tema clssico fluido cantabile, requer vibrato doce e estvel.",
            "notes": ["A4", "G4", "F4", "E4", "D4", "C4", "Bb3", "A3", "F4", "G4", "A4", "C5", "F5"]
        },
        {
            "id": "repertoire_f_solista",
            "composer": "Pablo de Sarasate",
            "obra": "Zigeunerweisen Op. 20 (Ciganas em F Menor)",
            "level": "Solista",
            "dificuldade": "Estilo cigano dramtico, staccato volante, pizzicato com mo esquerda.",
            "notes": ["C4", "F4", "Ab4", "G4", "F4", "E4", "F4", "G4", "Ab4", "C5", "Db5", "B4", "C5"]
        }
    ],
    "F#": [
        {
            "id": "repertoire_fs_iniciante",
            "composer": "Tradicional",
            "obra": "Escorregador em F Sustenido Maior",
            "level": "Iniciante",
            "dificuldade": "6 sustenidos na armadura. Posio dos dedos em sustenidos altos.",
            "notes": ["F#4", "A#4", "C#5", "F#5", "E#5", "C#5", "D#5", "C#5", "A#4", "G#4", "F#4"]
        },
        {
            "id": "repertoire_fs_intermedio",
            "composer": "Henryk Wieniawski",
            "obra": "Kujawiak (Mazurca em F Sustenido Menor)",
            "level": "Intermdio",
            "dificuldade": "Expressividade de dana polonesa, ritmo triplo e vibrato quente.",
            "notes": ["F#4", "G#4", "A4", "C#5", "F#5", "E5", "D5", "C#5", "B4", "A4", "G#4", "F#4"]
        },
        {
            "id": "repertoire_fs_avancado",
            "composer": "Charles Dancla",
            "obra": "Estudo Op. 73 N 12 (F Sustenido Menor)",
            "level": "Avanado",
            "dificuldade": "Dedilhado cromtico veloz e saltos rpidos na armadura menor.",
            "notes": ["F#4", "A4", "C#5", "F#5", "G#5", "A5", "C#6", "B5", "G#5", "E#5", "F#5"]
        },
        {
            "id": "repertoire_fs_solista",
            "composer": "Henryk Wieniawski",
            "obra": "Concerto n 1 em F Sustenido Menor Op. 14",
            "level": "Solista",
            "dificuldade": "Extrema dificuldade romntica, dcimas, oitavas e dedilhado veloz.",
            "notes": ["F#3", "C#4", "F#4", "A4", "C#5", "F#5", "A5", "G#5", "F#5", "E#5", "F#5", "C#5"]
        }
    ]
};

// Fallback generator para as tonalidades no mapeadas explicitamente
function getRepertoireForTonic(tonic, level) {
    const list = repertoireDb[tonic];
    if (list) {
        return list.find(item => item.level.toLowerCase() === level.toLowerCase()) || list[0];
    }
    return getTransposedFallback(tonic, level);
}

function getTransposedFallback(tonic, level) {
    const compositores = {
        "Iniciante": "Tradicional",
        "Intermdio": "L. van Beethoven",
        "Avanado": "F. Schubert",
        "Solista": "N. Paganini"
    };
    const obras = {
        "Iniciante": `Cano Folk em ${tonic}`,
        "Intermdio": `Hino  Alegria em ${tonic} (Adaptado)`,
        "Avanado": `Ave Maria em ${tonic} (Dueto/Posies)`,
        "Solista": `Tema e Variaes em ${tonic} (Capricho)`
    };

    let notes = ["C4", "E4", "G4", "C5", "B4", "G4", "A4", "C5", "G4", "E4", "F4", "D4", "C4"];
    if (level === "Iniciante") {
        notes = ["C4", "C4", "G4", "G4", "A4", "A4", "G4", "F4", "F4", "E4", "E4", "D4", "D4", "C4"];
    } else if (level === "Intermdio") {
        notes = ["E4", "E4", "F4", "G4", "G4", "F4", "E4", "D4", "C4", "C4", "D4", "E4", "E4", "D4", "D4"];
    } else if (level === "Solista") {
        notes = ["C4", "D4", "Eb4", "F#4", "G4", "Ab4", "B4", "C5", "B4", "Ab4", "G4", "F#4", "Eb4", "D4", "C4"];
    }

    const chromaticNotes = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"];
    const targetIdx = chromaticNotes.indexOf(tonic.replace("b", "").replace("#", ""));
    const shift = targetIdx > -1 ? targetIdx : 0;

    const transposedNotes = notes.map(n => {
        const letter = n.slice(0, -1);
        const oct = parseInt(n.slice(-1));
        let idx = chromaticNotes.indexOf(letter);
        if (idx === -1) idx = 0;
        let newIdx = (idx + shift) % 12;
        let octShift = Math.floor((idx + shift) / 12);
        let newName = chromaticNotes[newIdx];
        return `${newName}${oct + octShift}`;
    });

    return {
        "id": `fallback_${tonic}_${level}`,
        "composer": compositores[level] || "Tradicional",
        "obra": obras[level] || `Melodia em ${tonic}`,
        "level": level,
        "dificuldade": "Treino prtico de dedilhado e afinao harmnica nesta tonalidade.",
        "notes": transposedNotes
    };
}
