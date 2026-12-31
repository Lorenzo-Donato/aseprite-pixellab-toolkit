# Bíblia de Cabelos, Fios & Hair QA — Alikhann (Stray Byte Studios)

Padrões artísticos, critérios objetivos de QA e catálogo completo de revisita para os cabelos em **8 direções (`448×56` RGBA, `MID=(28,28)`, ordem `S/SE/E/NE/N/NW/W/SW`)**.

---

## 1. Princípios de Pixel Art para Cabelos (56×56)

1. **Nunca pintar "capacete liso":** toda massa interna deve ter **ritmo de mechas** (cristas iluminadas alternadas com sulcos profundos) usando pelo menos **5 tons** da rampa de cinza pura (`30, 74, 104, 140, 178, 220, 250`).
2. **Brilho anisotrópico na coroa:** faixa curva de destaque (`220` / `250`) deslocada para o alto à esquerda — evitando *pillow shading* circular.
3. **Rotação 3D real (`S / SE / E / NE / N / NW / W / SW`):** o motor 3D z-buffer (`hair.py`) usa oclusor de crânio/pescoço/ombros com exatamente os mesmos parâmetros de câmera de `tools/cabelos.py` (`TY=0.34, TZ=0.94, cy=26.5, r=(5.3, 5.7, 6.3)`).
4. **Pontas orgânicas & zero specks flutuantes:** nenhum pixel desconectado de `1–2 px` fora da silhueta; fios soltos e tranças em *chevron* afunilam com contorno limpo `30` e margem segura `≥ 2 px`.
5. **Tintabilidade universal:** todo cabelo de `human`/`isok`/novo é `R == G == B` (exceto chapéus de cogumelo `fungo_cab_*`, que mantêm pigmento próprio).

---

## 2. Ferramentas no `aseprite-mcp` (`hair.py`)

- `audit_hair_strip`: mede `hair_score` (0–100) e detecta `flat_helmet_blob`, `low_tone_depth`, `detached_floating_specks`, `static_2d_cutout`, `edge_bleed`, `half_alpha`, `non_grayscale` e `asymmetric_mirror`.
- `enhance_hair_strands`: limpa specks soltos, esculpe sulcos direcionais de fios, aplica brilho de coroa, adiciona pontas afuniladas simétricas e exporta `.png` ou `.aseprite` multi-camada (`hair_base`, `hair_strands`, `hair_sheen`).
- `generate_complex_hair`: gera os **10 novos estilos complexos 3D** em Python puro + Pillow (`cab_tranca_coroa`, `cab_valquiria`, `cab_ondas_cascata`, `cab_dreads_aneis`, `cab_cavalheiro_longo`, `cab_coque_trancado`, `cab_cortado_selvagem`, `cab_cacheados_volumosos`, `cab_tranca_lateral_longa`, `cab_pagem_runico`).

---

## 3. Escopo Revisado (`art_src/aseprite/hair_overhaul/`)

- `revisited_live/`: todos os **29 cabelos existentes** em `assets/characters/head/*_cab_*.png` (originais mantidos intactos no branch de arte; versões refinadas com fios, brilho e limpeza de specks).
- `revisited_pack/`: todos os **12 cabelos do pacote de customização** (`customization_engine.py`) reescritos com mechas, tranças *chevron*, cachos em C e rotação 3D real.
- `new_complex/`: **10 novos cabelos complexos 3D** (`.png` + `.aseprite` 8 frames com tags `S..SW`).

---

## 4. Pranchas & Comandos

- [`docs/art_reports/hair_before_after_sheet.png`](art_reports/hair_before_after_sheet.png)
- [`docs/art_reports/hair_complex_catalog_sheet.png`](art_reports/hair_complex_catalog_sheet.png)
- [`docs/art_reports/hair_macro_closeup_sheet.png`](art_reports/hair_macro_closeup_sheet.png)
- [`docs/art_reports/hair_qa_report.md`](art_reports/hair_qa_report.md)

```powershell
python -m tools.art_toolkit hair-qa
python -m tools.art_toolkit hair-export assets/characters/head
python -m tools.art_toolkit chaos --seed 42 --rounds 120   # 15/15 Macaquinhos do Caos
```
