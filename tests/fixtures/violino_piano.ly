\version "2.24.0"
\header { title = "Sonatina" composer = "Teste (violino e piano)" tagline = ##f }
\paper { #(set-paper-size "a4") }
violino = \relative c'' { \clef treble \key d \major \time 4/4
  d4 e fis g | a2 b4 a | g8( fis e d) cis4 b | a1 |
  b4 cis d e | fis2 e4 d | cis8( d e fis) g4 e | d1 \bar "|." }
md = \relative c' { \clef treble \key d \major <d fis a>1 | <d fis a> | <e g b> | <cis e a> | <d fis b> | <d fis a> | <e g a> | <d fis a> }
me = \relative c { \clef bass \key d \major d1 | d | e | a, | b | d | a | d }
\score { << \new Staff \with { instrumentName = "Violino" } \violino
            \new PianoStaff \with { instrumentName = "Piano" } << \new Staff \md \new Staff \me >> >> }
