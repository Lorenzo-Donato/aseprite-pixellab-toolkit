# Bíblia de Cavalaria, Montarias & Estábulos — Alikhann (Stray Byte Studios)

Arquitetura técnica, biomecânica equestre/aviária, encaixe multi-espécie e direção artística de montarias e estábulos (**`112×96` RGBA, `8` direções, `feet_y = 84`, alfa estritamente binário `0/255`**).

> **Aviso de Cânone (`docs/CANON.md` rev. 2):** a montaria aviária **`strider_avian` (*Corredor Plumado*)**, inspirada em ratitas reais e em referências clássicas (Chocobo / Peco-Peco), está marcada como **`PROTOTYPE`** — sua origem e nome definitivos dependem de aprovação autoral.

---

## 1. Contrato das 8 Direções & Oclusão em 3 Camadas

Todas as montarias e cavaleiros seguem **estritamente as 8 direções de Alikhann (`S, SE, E, NE, N, NW, W, SW`)**:
- **`S` (0):** frente pura (peito/cabeça à frente, cauda oculta).
- **`SE` (1) / `SW` (7):** 3/4 frente — **peito e cabeça descendo em primeiro plano**, garupa recuando; rosto do cavaleiro voltado para a câmera.
- **`E` (2) / `W` (6):** perfil lateral completo.
- **`NE` (3) / `NW` (5):** 3/4 costas — **garupa e cauda em primeiro plano**, cabeça recuando **atrás do tronco do cavaleiro**; costas do cavaleiro voltadas para a câmera!
- **`N` (4):** costas puras (garupa e cauda em primeiro plano, orelhas/crista acima dos ombros).
- **Invariantes verificados por `audit_mounted_sprite` e Monkey #16:** `diag_se_ne_delta >= 0.10` (proíbe copiar `SE` em `NE`!) e espelho geométrico exato `mirror_iou >= 0.90` em `SE_SW`, `E_W`, `NE_NW` nos mounts base.

Regra inviolável de renderização em **3 camadas de oclusão** (+ arma montada):

1. **`mount_back`:** pernas distantes, cauda, barril/tronco, arreio/barding e pescoço/cabeça nas vistas de costas (`N`, `NE`, `NW`).
2. **`rider_mounted`:** cavaleiro ancorado estritamente pela **pelve (`hip`) em `(saddle_x, saddle_y)`** — **nunca pelos pés!** A perna distante fica atrás do tronco da montaria; a perna próxima dobra para frente no joelho até **`stirrup_socket`**, com queda (`stirrup_drop_px`) calculada a partir de `H * (thigh + shin)` reais de cada espécie (`tools/rig/rig.py` / `proportions.py`).
3. **`mount_front`:** pescoço/cabeça em primeiro plano nas vistas frontais/laterais (`S`, `SE`, `E`, `SW`, `W`), arção dourado da sela, estribo próximo e **rédeas** ligando o freio/bico à mão esquerda do cavaleiro (`rein_hand_socket`).
4. **`mounted_weapon`:** lança de cavalaria (*couching*), machado, sabre ou arco.

---

## 2. Montarias Implementadas (`cavalry.py`)

| Tipo | Silhueta / Biomecânica | Pelagens / Plumagens | Barding |
|---|---|---|---|
| `warhorse` (Destrier) | Musculoso, pescoço arqueado, 4 tempos assimétricos Muybridge no galope + fase de suspensão, trote diagonal 2 tempos | `bay`, `black`, `dapple_gray`, `chestnut` | `none`, `leather`, `iron` (+ chanfron) |
| `mountain_pony` | Compacto, largo, boletos peludos — ideal para **Anões Heroicos**, Halflings e Goblins | `chestnut`, `bay`, `black`, `dapple_gray` | `none`, `leather`, `iron` |
| `strider_avian` **`PROTOTYPE`** | Ave bípede de corrida (ratita / Chocobo / Peco-Peco): pernas digitígradas, garras 3 dedos, cauda em leque contrabalançando o pescoço em S, bico adunco e crista | `ochre_gold`, `ash_slate`, `forest_moss`, `crimson_crest` | `none`, `leather`, `iron` |

---

## 3. Estudo Histórico de Hipismo & Combate Montado

- **Andaduras (Muybridge / *Horse Gaits*):** *idle* (respiração/cauda, `feet_y` fixo), *trot* (pares diagonais `FL+BR` ↔ `FR+BL`), *gallop* (4 tempos assimétricos com suspensão) e *charge* (pescoço baixo, inclinação `+26°`).
- **Combate Montado (*Rossfechten* — Talhoffer / Fiore dei Liberi / Xenofonte):** lança apoiada no vão do braço (*couched*) estendida à frente com *vamplate* de proteção; rédeas sempre na mão esquerda; peso equilibrado sobre o estribo com tronco levemente inclinado à frente durante o galope.

---

## 4. Props de Estábulo (`48×48`, `≤ 32` cores, alfa binário)

- `stable_hitching_post` (amarradouro de carvalho com argolas de ferro e corda)
- `stable_water_trough` (bebedouro de madeira com aros de ferro e água)
- `stable_hay_bale` (fardo de feno atado com barbante)
- `stable_saddle_rack` (cavalete com sela de couro e estribos)
- `stable_stall_gate` (portão de baia com dobradiças de ferro e tranca dourada)

---

## 5. Blueprint Futuro de Gameplay (Godot — `Planejado`)

1. **Estado `MOUNTED` em `scripts/actors/player.gd`:** aplica `speed_mult` (`1.65×` trote / `2.25×` galope em `warhorse`, `2.05×` em `strider_avian`), consumo de estamina da **montaria** (barra independente da do jogador!) e desmontar/queda por quebra de postura.
2. **Carga de Cavalaria:** dano escalado por velocidade relativa + empurrão alto + `fx_wall_clang` se bater em parede.
3. **Estábulo em Trov:** interação com o mestre de estábulos para guardar, trocar barding/plumagem e descansar a montaria (usando `cavalry_sockets.json`!).

---

## 6. Pranchas Visuais & Comandos

- [`docs/art_reports/cavalry_mounts_turnaround_sheet.png`](art_reports/cavalry_mounts_turnaround_sheet.png)
- [`docs/art_reports/cavalry_multi_species_fit_sheet.png`](art_reports/cavalry_multi_species_fit_sheet.png)
- [`docs/art_reports/cavalry_stables_diorama_sheet.png`](art_reports/cavalry_stables_diorama_sheet.png)
- [`docs/art_reports/cavalry_gaits_demo.gif`](art_reports/cavalry_gaits_demo.gif)
- [`docs/art_reports/cavalry_sockets.json`](art_reports/cavalry_sockets.json)

```powershell
python -m tools.art_toolkit fetch-cavalry-refs
python -m tools.art_toolkit cavalry-qa
python -m tools.art_toolkit cavalry-export assets/mounts
python -m tools.art_toolkit chaos --seed 42 --rounds 120   # 16/16 Macaquinhos do Caos
```
