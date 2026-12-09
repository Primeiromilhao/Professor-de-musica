\version "2.24.0"
\header { title = "Duo" composer = "Teste (violino e piano, piano com hastes)" tagline = ##f }
\paper { #(set-paper-size "a4") }
violino = \relative c'' { \clef treble \key g \major \time 4/4
  g4 a b c | d2 e4 d | c8( b a g) fis4 e | d1 | g4 a b c | d2 b4 g | a8( b c d) e4 fis | g1 \bar "|." }
md = \relative c' { \clef treble \key g \major b4 d g d | b d g d | c e a e | a, d fis d | b d g d | b d g d | c e a e | b d g2 }
me = \relative c { \clef bass \key g \major g4 d' g, d' | g, d' g, d' | a e' a, e' | d, a' d, a' | g d' g, d' | g, d' g, d' | a e' a, e' | g,2 g }
\score { << \new Staff \with { instrumentName = "Violino" } \violino
            \new PianoStaff \with { instrumentName = "Piano" } << \new Staff \md \new Staff \me >> >> }
