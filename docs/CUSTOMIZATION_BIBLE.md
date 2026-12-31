# Alikhann — Bíblia de Customização de Personagens (`docs/CUSTOMIZATION_BIBLE.md`)

Sistema procedural e editável em **8 direções (`448×56` RGBA, `MID = (28, 28)`, ordem `S/SE/E/NE/N/NW/W/SW`)** cobrindo todas as **9 espécies** de Alikhann (`humano`, `elfo`, `anao`, `halfling`, `goblin`, `isok`, `amurrun`, `fungo`, `kobold`), masculino e feminino.

> **Isolamento:** todos os `104` PNGs e fontes `.aseprite` editáveis ficam em `art_src/aseprite/customization_pack/` (sem conflito com `main`). Para aplicar em qualquer `assets/characters/head/` use `python -m tools.art_toolkit customization-export <destino>`.

---

## 1. Convenção Técnica (compatível com `Looks.wear()` / `tools/rostos.py` / `tools/cabelos.py`)

- **Dimensão:** `448×56` px (`8` quadros de `56×56`, centro `(28, 28)`).
- **Alfa:** estritamente binário (`0` ou `255`), margem transparente de segurança `≥ 2 px` em toda célula.
- **Tinting dinâmico (frills Kobold, cabelos e topetes Isok):** escala de cinza pura (`R == G == B`, contorno `30`, tons `74 / 104 / 140 / 178 / 220 / 250`) para receber automaticamente todas as **13 cores** de `data/looks.json`.
- **Peças com cor fixa:** rostos (paleta fiel a `tools/povos.py`), chapéus de `fungo` e acessórios/marcas.
- **Assimetria intencional:** `frill_quebrado`, `cab_franja_olho`, `isok_cab_orelha_laco`, `marca_monoculo`, `marca_piercing_sobrancelha`, `marca_flor_orelha`, `marca_cicatriz_garra` e rostos `astuto` são gerados nas 8 direções sem espelhamento cego.

---

## 2. Catálogo Completo (`104` tiras)

### A. Rostos — `72` tiras (`9 espécies × M/F × 4 estilos`)
- `sereno` — feições equilibradas e expressão clássica.
- `severo` — sobrancelha fechada, olhar duro, presas em `goblin`/`kobold`/`amurrun`.
- `astuto` — sobrancelha erguida e sorriso assimétrico.
- `ancestral` — olhar calejado com marca cultural própria da espécie (runa, cicatriz, esporos, escamas douradas).

### B. Kobold Frills, Chifres & Cristas — `8` tiras (escala de cinza tintável + `.aseprite` editável)
`frill_leque`, `frill_espinhos`, `frill_chifres_longos`, `frill_chifres_ariete`, `frill_coroa_real`, `frill_barbela`, `frill_crista_alta`, `frill_quebrado`.

### C. Novos Cabelos & Chapéus — `12` tiras
- Humanoides/goblin/amurrun (tintáveis): `cab_lobo`, `cab_undercut`, `cab_viking_tranca`, `cab_ondas_longas`, `cab_coque_duplo`, `cab_meio_preso`, `cab_franja_olho`, `cab_crespo_curto`.
- Isok (tintáveis): `isok_cab_mohawk_tranca`, `isok_cab_orelha_laco`.
- Fungo (cor fixa): `fungo_cab_amanita`, `fungo_cab_morel`.

### D. Novos Acessórios & Marcas — `12` tiras
`marca_oculos`, `marca_monoculo`, `marca_argola_nariz`, `marca_piercing_sobrancelha`, `marca_flor_orelha`, `marca_diadema_runa`, `marca_mascara_meia`, `marca_cicatriz_garra`, `marca_runas_arcanas`, `marca_lenco_pirata`, `marca_coroa_folhas`, `marca_aneis_chifre`.

---

## 3. Integração em `data/looks.json` e `scripts/actors/looks.gd`

Veja o patch pronto em [customization_looks_patch.json](art_reports/customization_looks_patch.json):
- Adicionar chaves opcionais retrocompatíveis em `Looks.BLANK`: `"face_style": "sereno"` e `"frill": ""`.
- Na tela de criação, expor **Rosto** (4 estilos por espécie/gênero), **Frill** (para `kobold`, usando a mesma cor `tone` do `hair_color`), **Cabelos** (+12 opções) e **Acessórios/Marcas** (+12 opções).

---

## 4. Comandos CLI

```powershell
$env:PYTHONUTF8="1"
$env:PYTHONUSERBASE="C:\Users\loren\AppData\Roaming\Python"

# Gera 104 tiras, empacota .aseprite, audita via aseprite-mcp e gera pranchas + lab HTML
python -m tools.art_toolkit customization-qa

# Exporta todas as 104 tiras PNG para um diretório assets/characters/head/
python -m tools.art_toolkit customization-export "C:\caminho\para\assets\characters\head"

# Todos os 10 Macaquinhos do Caos (inclui customization_qa)
python -m tools.art_toolkit chaos --seed 42 --rounds 120
```

Saídas visuais em `docs/art_reports/`:
- [custom_faces_sheet.png](art_reports/custom_faces_sheet.png)
- [custom_kobold_frills_sheet.png](art_reports/custom_kobold_frills_sheet.png)
- [custom_hairs_accessories_sheet.png](art_reports/custom_hairs_accessories_sheet.png)
- [customization_lab.html](art_reports/customization_lab.html)
- [customization_qa.json](art_reports/customization_qa.json)
