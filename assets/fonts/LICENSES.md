# Font licences

| File | Font | Licence | Evidence |
|---|---|---|---|
| `ScheherazadeNew-Regular.ttf`, `ScheherazadeNew-Bold.ttf` | Scheherazade New 4.500, © 1994-2026 SIL Global | SIL Open Font License 1.1 | Licence text is embedded in each font's `name` table (ID 13/14); read with fontTools |

The OFL allows bundling and redistribution with software as long as the
copyright notice and licence travel with the font (they are embedded in the
files) and the font is not sold on its own. Reserved Font Names: "Scheherazade", "SIL".

## Removed fonts

- `KFGQPC-Uthmanic-HAFS.otf`: its embedded name table says *Noto Naskh Arabic
  2.021* with no licence string, so its identity and licence could not be
  confirmed. Removed rather than redistributed on a guess. It covered all
  codepoints (see `tools/font_audit.py`) but gave no benefit over Scheherazade New.
  The real KFGQPC Uthmanic Hafs font has its own King Fahd Complex terms; check
  them before adding it.
- `Montserrat-Regular.ttf`: unused (only a stale test referenced it).
- `ScheherazadeNew.zip`: a 9-byte placeholder, not a font.
