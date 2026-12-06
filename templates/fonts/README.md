# Bundled fonts

Inter (text) and Jost (headings) are bundled so that every machine, the laptop and the
server, produces the same PDF. Both are licensed under the SIL Open Font License 1.1; the
licence texts are next to the fonts (`inter/OFL.txt`, `jost/OFL.txt`). The font files are
unmodified copies of the upstream release files.

| Family | Version | Source | Licence | Copyright |
|---|---|---|---|---|
| Inter | 4.1 (font version 4.001) | https://github.com/rsms/inter/releases/tag/v4.1, file `Inter-4.1.zip`, folder `extras/ttf/` | SIL OFL 1.1 | Copyright 2016 The Inter Project Authors |
| Jost | 3.5 (font version 3.500) | https://github.com/indestructible-type/Jost/releases/tag/3.5, file `Jost.zip`, folder `fonts/ttf/` | SIL OFL 1.1 | Copyright 2019 indestructible type* |

## Files

Only the weights and styles that `templates/css/` uses are included, as static TrueType
files (WeasyPrint embeds them without extra dependencies).

| File | Weight | Style | Used for |
|---|---|---|---|
| `inter/Inter-Regular.ttf` | 400 | normal | running text, tables |
| `inter/Inter-Italic.ttf` | 400 | italic | emphasis, reference rows, `<5` marker |
| `inter/Inter-Medium.ttf` | 500 | normal | key-finding text, page numbers |
| `inter/Inter-SemiBold.ttf` | 600 | normal | bold text (`strong`), table headings |
| `jost/Jost-500-Medium.ttf` | 500 | normal | cover subtitle |
| `jost/Jost-600-Semi.ttf` | 600 | normal | small headings, labels |
| `jost/Jost-700-Bold.ttf` | 700 | normal | chapter and callout titles |
| `jost/Jost-800-Heavy.ttf` | 800 | normal | cover title, chapter number |

The `@font-face` rules are in `templates/css/fonts.css`. If the CSS starts to use another
weight or style, add the file from the same upstream release and a rule there; do not
let WeasyPrint synthesise bold or italic faces.
