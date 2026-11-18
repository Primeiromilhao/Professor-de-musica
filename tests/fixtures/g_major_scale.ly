\version "2.24.0"
\header { title = "Escala de Sol Maior" composer = "Exercício" tagline = ##f }
\paper { #(set-paper-size "a4") }
\relative c' {
  \clef treble \key g \major \time 4/4
  g4 a b c | d e fis g | a b c d | e fis g2 |
  g4 fis e d | c b a g | fis e d c | b a g2 \bar "|."
}
