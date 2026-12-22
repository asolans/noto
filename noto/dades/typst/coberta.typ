// La coberta tipogràfica de l'EPUB, quan el projecte no en té cap d'imatge (01 - Format, §13).
// Noto la fa amb `typst compile --format png`, i li passa el text amb `--input` (titol,
// subtitol, autor, idioma): així no cal escapar res. 100 × 150 mm a 406,4 ppp: 1600 × 2400 px.
#let dada(nom) = sys.inputs.at(nom, default: "")
#set page(width: 100mm, height: 150mm, margin: 0mm, fill: rgb("#2b3a4a"))
#set text(font: "Libertinus Serif", fill: rgb("#f3eee4"), hyphenate: false,
  lang: if dada("idioma") != "" { dada("idioma").split("-").first() } else { "ca" })
#if dada("autor") != "" {
  place(top + center, dy: 22mm, block(width: 84mm, align(center,
    text(size: 11pt, tracking: 0.12em, smallcaps(dada("autor"))))))
}
#place(horizon + center, dy: -6mm, block(width: 80mm, align(center)[
  #text(size: if dada("titol").len() > 40 { 22pt } else { 30pt }, dada("titol"))
  #v(4mm)
  #line(length: 18mm, stroke: 0.6pt + rgb("#c9a96e"))
  #if dada("subtitol") != "" {
    v(3mm)
    text(size: 12pt, style: "italic", dada("subtitol"))
  }
]))
