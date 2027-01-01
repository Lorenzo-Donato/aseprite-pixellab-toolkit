# Alikhann — Bíblia de Poses Narrativas & Cutscene QA (`docs/CUTSCENE_POSE_QA_BIBLE.md`)

Documentação técnica e artística da engine de poses narrativas em 8 direções, composição cinematográfica nativa `320×180` e QA automatizado de cutscenes em pixel art.

> **Preservação:** nenhum arquivo em `assets/cine/*.png`, `data/quadros.json`, `data/cutscenes.json`, `story/cenas.txt` ou `scripts/cine/*.gd` é modificado por esta engine. Todas as saídas ficam em `art_src/aseprite/cutscene_poses/`, `art_src/aseprite/cutscene_shots/` e `docs/art_reports/`.

---

## 1. Catálogo de 12 Poses Narrativas (`80×80`, `FEET=(40, 64)`, `PITCH=20°`)

As 13 cutscenes atuais de Alikhann utilizam apenas **3 poses** (`idle`, `kneel`, `cast`). A nova engine adiciona **12 poses expressivas** com cinemática 3D real, lag secundário de capa/cauda, feições emocionais e props com luz Bayer 4×4:

| Pose | Espécie demo | Prop | Uso narrativo |
|---|---|---|---|
| `inspect_letter` | `human` | `letter` | Leitura da carta lacrada |
| `lift_ally_brace` | `human` | — | Apoiar ou erguer aliado |
| `oath_salute` | `human` | `sword` | Saudação e juramento da ordem |
| `plead_mercy` | `human` | — | Súplica ou hesitação moral |
| `triumph_rally` | `human` | `sword` | Chamado de coragem |
| `kneel_oath` | `dwarf` | `sword` | Juramento ajoelhado |
| `exhausted_lean` | `dwarf` | `sword` | Exaustão pós-combate |
| `lantern_raise` | `amurrun` | `lantern` | Vigília na neblina |
| `whisper_conspire` | `amurrun` | — | Confidência lateral |
| `grieve_collapse` | `isok` | `candle` | Luto e vigília |
| `point_accuse` | `isok` | — | Acusação frontal |
| `channel_arcane` | `elf` | `orb` | Canalização arcana (ciano mana) |

---

## 2. 5 Perfis Anatômicos de Espécie

- **`human`** (`H=48`, equilibrado, capa de Trov)
- **`dwarf`** (`H=41`, ombros largos `shw=0.205`, barba trançada com fecho dourado)
- **`amurrun`** (`H=49`, esguio, orelhas felinas e cauda curvada com lag)
- **`isok`** (`H=48`, focinho reptiliano, cristas dorsais e cauda longa)
- **`elf`** (`H=53`, alto/esguio, orelhas longas e manto arcano)

---

## 3. Os 8 Pilares do `cutscene_score` (0–100, notas `S / A / B / C / F`)

1. **Resolução exata `320×180`** (grade inteira sem mixels)
2. **Orçamento de paleta (`≤48–64` cores)** + **alfa binário (`0/255`)**
3. **Estabilidade temporal** (`mean_boil_rate ≤ 0.35`, `max_cut_luma_jump ≤ 105`, sequência não-estática)
4. **Zona segura de letterbox (`y=20..160`)** (contraste útil `≥ 0.55`)
5. **Banda de legenda `CineScreen` (`y=151..180`)** — detecta `subtitle_occludes_actor` quando cabeças invadem `y ≥ 151`
6. **Separação figura-fundo** (contraste ator vs entorno `≥ 4.5` luma)
7. **Linha de olhar (eyeline)** em diálogos de 2 atores (`broken_eyeline`)
8. **Regra dos terços & ritmo** (alinhamento + variação de delta entre holds e picos)

### Regras Multi-Plano (`audit_cutscene_sequence`)
- **Continuidade de luminância** entre cortes (`cross_cut_luma_jump`).
- **Regra dos 180°** (`180_rule_violation`): atores persistentes não podem inverter lado esquerdo/direito entre cortes consecutivos sem plano de transição (`is_transition: true`).

---

## 4. API `aseprite-mcp` (`aseprite_mcp/tools/cutscene.py`)

- `generate_cutscene_pose_sprite(...)`
- `audit_pose_silhouette(...)`
- `compose_cutscene_shot(...)`
- `audit_cutscene_qa(...)`
- `audit_cutscene_sequence(...)`
- Guia contextual: `animation_workflow_guide("cutscene")`

---

## 5. CLI & Macaquinho do Caos #20

```powershell
python -m tools.art_toolkit cutscene-qa
python -m tools.art_toolkit chaos --seed 42 --rounds 40
```

O **Macaquinho #20 (`cutscene_pose_qa`)** valida as 12 poses (alfa binário, dimensões, `silhouette_score`, simetria 8-dir), os 4 planos `320×180`, injeção de falhas (`half_alpha`, `edge_bleed`, `subtitle_occludes_actor`, `broken_eyeline`, `180_rule_violation`), as 9 placas `assets/cine/*.png` e os 13 roteiros de `data/cutscenes.json`.

---

## 6. Saídas Visuais (`docs/art_reports/`)

- `cutscene_poses_catalog_sheet.png`
- `cutscene_8dir_turnaround_sheet.png`
- `cutscene_qa_shots_sheet.png`
- `cutscene_demo_reel.gif`
- `cutscene_qa.json`
