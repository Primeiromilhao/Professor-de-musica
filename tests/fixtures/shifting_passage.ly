\version "2.24.0"
\header { title = "Passagem com Mudancas" composer = "Teste" tagline = ##f }
\paper { #(set-paper-size "a4") }
\relative c'' {
  \clef treble \key a \major \time 4/4
  a8( b cis d) e( fis gis a) | b( cis d e) fis4 e | d8( cis b a) gis( fis e d) | cis4 b a2 |
  a'8 gis fis e d cis b a | e'4 cis a2 \bar "|."
}
