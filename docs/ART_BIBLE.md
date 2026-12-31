# Bíblia Artística — Alikhann (Stray Byte Studios)

Documento técnico e artístico versionado para orientar refinamentos manuais, geração assistida (PixelLab) e automação via **Alikhann Art Toolkit** e **Aseprite CLI/Lua**.

---

## 1. Escala, Perspectiva e Grade do Mundo

| Métrica | Valor | Regra |
|---|---|---|
| Tile base | `32 × 32 px` | Sem escala fracionada no mundo |
| Altura padrão de personagem | `~50–53 px` | `human`/`human_f`: `51,9 px` em repouso |
| Altura mínima de porta | `58 px` | Sempre maior que qualquer personagem |
| Célula de corpo (`rig.json`) | `80 × 80 px` | `8` direções (`S, SE, E, NE, N, NW, W, SW`) |
| Célula de cabeça/orelha | `56 × 56 px` | Encaixe por âncora `(hx, hy, rot, frame)` |
| Contorno padrão (`ink_hex`) | `#161016` | Escuro, não preto absoluto (#000000) |
| Alfa | Binário (`0` ou `255`) | Proibida meia transparência em sprites |

Perspectiva: **3/4 top-down** (rosto, frente do tronco e topo da cabeça visíveis ao mesmo tempo). Iluminação global vinda do **alto à esquerda**.

---

## 2. Anatomia e Silhuetas das 7 Ancestralidades

| Povo | Corpo base | Altura média (folha) | Drift 8-dir | Estado da silhueta | Características e próximo refinamento |
|---|---|---|---|---|---|
| `humano` | `human` / `human_f` | `51,9 px` | `2 px` | Única (aprovada) | Proporção adulta equilibrada, ombros legíveis. |
| `isok` | `isok` / `isok_f` | `52,9 / 53,4 px` | `3 / 3 px` | Única (aprovada) | Focinho alongado, orelhas redondas, cauda rosa, leve corcunda. Drift vertical de `isok_f` reduzido para `3 px` (`feet_dy [1, 3]`) via `refine_sprites.py`. |
| `goblin` | `goblin` (`human` + corte `-8 px` em runtime) | `51,9 px` base | `2 px` | Orelhas + pele próprias | Orelhas pontudas furam elmos. Prioridade futura: tronco/braços mais compactos dedicados. |
| `amurrun` | `amurrun` (`human` + cauda/orelhas) | `51,9 px` base | `2 px` | Orelhas + cauda + pelagem | Orelhas verticais, juba facial e patas marcadas. |
| `elfo` | `elfo` / `elfo_f` (+3 px runtime) | `51,9 px` folha | `2 px` | Única (aprovada) | Folha própria (`skin0..3` + `_2m`): cintura afilada, sub-túnica verde-sálvia com detalhe dourado envelhecido, pele luminosa fria e `elfo_orelha0..3.png`. |
| `anao` | `anao` / `anao_f` (-5 px / porte +1 runtime) | `51,9 px` folha | `2 px` | Única (aprovada) | Folha própria (`skin0..3` + `_2m`): tronco e ombros mais largos, sub-túnica couro-terra com detalhe bronze, pele avermelhada quente. |
| `halfling` | `halfling` / `halfling_f` (-8 px runtime) | `51,9 px` folha | `2 px` | Única (aprovada) | Folha própria (`skin0..3` + `_2m`): ombros compactos, sub-túnica musgo-ocre com detalhe cânhamo, pés descalços sombreados e `halfling_orelha0..3.png`. |

---

## 3. Paletas, Materiais e Contraste

### Regras cromáticas
- **Ciano é exclusivo de mana e resquícios** (Fontes Residuais, vitrais/janelas mágicas, saque, efeitos arcanos).
- **Objetos:** limite rígido `90` cores, alvo recomendado `≤ 36` cores (`126` objetos auditados, `0` fora da regra, `19` acima do alvo de 36).
- **Contraste figura-fundo (luminância média medida em `qa_report.md`):**
  - Pisos: Trov `52,6` · Esgotos `49,6` · **Capela `60,1`** (antes `85,7`; escurecida via `refine_sprites.py` mantendo as 6 cores e o mosaico dourado).
  - Personagens: Elfo `112,3` · Humano `110,7` · Halfling `110,5` · Amurrun `110,3` · Anão `108,0` · Isok `97,1` · Goblin `95,4`
  - Separação mínima figura-fundo na Capela elevada de `~9,7` para **`35,3–52,2` luma**.

### Guia de materiais (rampas de 3 a 5 tons com hue shifting)
- **Aço escuro:** base frio azulado, destaque quase branco frio, sombra roxo-grafite.
- **Bronze envelhecido:** quente ocre-acobreado, sombra marrom-escura (acabamento de guardas, elmos e molduras de UI).
- **Couro:** tons quentes terrosos dessaturados, sem brilho especular duro.
- **Linho/tecido:** contraste baixo interno para não competir com o rosto nem com a arma.
- **Pelos e pelagens:** clusters curtos acompanhando volume; evitar ruído de pixel único.

---

## 4. Camadas de Equipamento, Z-Order e Sockets

1. **Regra inquebrável:** a arma **nunca** é desenhada no corpo. Corpo, armadura (`pernas`, `pes`, `tronco`, `maos`), rosto, marca, barba, cabelo, elmo, orelhas, cauda, escudo e arma são camadas independentes.
2. **Paridade auditada (`equipment_engine.py`):**
   - `46/46` armas modulares (`42` folhas `held/*.png` + `punhos`/ocultas).
   - `35` camadas de armadura (com paridade masculina/feminina e folhas `_2m`).
   - `16` folhas de orelhas (`4` ancestralidades com orelha externa × `4` peles).
   - `0` assets ausentes.
3. **Oclusão de costas:** nas direções `N`, `NE` e `NW`, mãos/braços à frente do corpo não aparecem sobre o tronco (`tools/costas.py` + `tools/arte_confere.py`).
4. **Elmos fechados:** `helm_iron`, `hood_robe`, `helm_black`, `hood_ash`, `mask_beak` escondem o rosto de povos com orelha externa para evitar clipping.

---

## 5. Animação e Impacto de Combate

- Fases obrigatórias: **Antecipação** (com brilho de leitura) → **Ativa** (varredura exata pela pose da lâmina/punho) → **Recuperação** (peso e vulnerabilidade).
- Semântica dos brilhos: **dourado** (aparável), **vermelho** (só esquiva), **prateado** (inimigo vai aparar).
- **Combate desarmado (`punho`):** usa poses de soco (`thrust1`/`thrust2`), som grave de deslocamento de ar e sem rastro de espada.
- **Escudada (`cavaleiro`):** usa pose `block`, tipo `impacto`, som de impacto de escudo e sem rastro de espada; exige escudo equipado.

---

## 6. Padrões Empíricos do PixelLab (1.100 registros locais)

Análise estritamente local e somente-leitura sobre `art_src/manifest.jsonl`:
- **Distribuição por tipo:** `skeleton-v3` (`802`), `pixen` (`184`), `sfx` (`48`), `character_state` (`14`), `equipment` (`13`), `music` (`10`), `vfx` (`10`), `character` (`9`), `texture` (`7`), `tileset` (`3`).
- **Tamanhos de animação mais consistentes:** `15` quadros (`365`), `12` quadros (`331`), `14` quadros (`106`).
- **Regras de prompt que melhor preservaram consistência:**
  - `empty hands` (`808` ocorrências) / `empty fists` (`389`) / `no weapon` (`10`) / `no helmet` (`2`) / `no cape` (`6`) garantem separação modular.
  - `single isolated` (`153`), `no ground` (`132`), `no text` (`159`) evitam sujeira de fundo.
  - `lying perfectly horizontal` + `handle on the left, pointing to the right` (`21`) padroniza armas para rotação automática em `tools/build_assets.py`.
  - `character_state` encadeando a partir do mesmo personagem-âncora (`src`) preserva proporção entre armaduras e povos.
- **Limitação atual:** créditos do PixelLab esgotados até `2027-01-11`. Nenhuma geração externa foi executada.

---

## 7. Fluxo Aseprite & Alikhann Art Toolkit (Reutilizável para Encourado)

O pacote `tools/art_toolkit/` usa **apenas a biblioteca padrão do Python 3** (zero dependência de `numpy`/`Pillow`) e lê um perfil JSON (`tools/art_toolkit/profiles/alikhann.json`), podendo ser reaproveitado em **Encourado** criando `profiles/encourado.json`.

### Ambiente verificado nesta máquina
- **Aseprite CLI:** `C:\Program Files (x86)\Steam\steamapps\common\Aseprite\Aseprite.exe` (`138` arquivos `.aseprite` em `art_src/`).
- **Lua Bridge headless:** `tools/art_toolkit/aseprite_bridge.lua` validado em modo somente-leitura (`art_src\aseprite\cine\baixa.aseprite`: `320×180`, `48` quadros, `40` cores).

### Comandos
```powershell
python -m tools.art_toolkit report     # Gera qa_report.json, qa_report.md, preview_sheet.png e preview_lab.html
python -m tools.art_toolkit anatomy    # Auditoria anatômica 8 direções e ancoragem dos pés
python -m tools.art_toolkit equipment  # Valida separação modular e folhas _2m/orelhas
python -m tools.art_toolkit animation  # Valida tags, limites e saltos de centroide
python -m tools.art_toolkit palette    # Auditoria não-destrutiva (alfa, órfãos, ciano, contraste)
python -m tools.art_toolkit pixellab   # Estatísticas locais de art_src/manifest.jsonl
python -m tools.art_toolkit aseprite   # Inventário de arquivos .aseprite e executável
python -m tools.art_toolkit preview    # Gera apenas preview_sheet.png e preview_lab.html
python -m tools.art_toolkit.refine_sprites all  # Aplica refinamentos determinísticos (isok_f, capela, elfo/anao/halfling)
python -m unittest discover -s tools/art_toolkit -p "test_*.py" -v
```

### Saídas geradas em `docs/art_reports/`
- [qa_report.md](art_reports/qa_report.md) — resumo legível das auditorias
- [qa_report.json](art_reports/qa_report.json) — dados estruturados para CI/regressão
- [preview_sheet.png](art_reports/preview_sheet.png) — contact sheet 8 direções sobre piso de Trov com pivô dourado dos pés
- [preview_lab.html](art_reports/preview_lab.html) — inspetor interativo (zoom `1×`/`2×`/`4×`, troca de fundo)

---

## 8. Critérios de Aceitação para Novos Assets
1. Dimensão exata conforme o perfil (`80×80`, `56×56`, tile `32×32`, porta `≥ 58 px`).
2. Alfa binário (0 ou 255), zero pixels soltos fora da lista permitida.
3. Ciano restrito aos itens/efeitos de mana.
4. Sem arma desenhada no corpo; encaixes validados nas 8 direções.
5. Inspecionado em **escala 1× real** no `preview_lab.html` e dentro do jogo (`--dev=lab`).
6. Documentar proveniência (manual, Aseprite, PixelLab ou referência de estudo) conforme `docs/ART_REFERENCES.md`.

---

## 9. Diversidade Corporal, Escala Monk MST-01..10 e Macaquinhos do Caos

O módulo `tools/art_toolkit/proportions.py` (stdlib pura) centraliza:
- **18 arquétipos anatômicos parametrizados** compatíveis com `tools/rig/rig.py`:
  - **10 arquétipos de diversidade humana:** `average_adult`, `tall_slender`, `short_compact`, `broad_stocky`, `heavy_stout`, `petite_agile`, `athletic_broad`, `elder_stooped`, `youth_compact`, `towering_brute`.
  - **8 ancestralidades de Alikhann:** `humano`, `elfo`, `anao`, `halfling`, `goblin`, `isok`, `amurrun`, `fungo`.
- **16 rampas cromáticas monotônicas de 4 tons (`#161016` + sombra, médio e luz):**
  - **Escala Monk (`MST-01..MST-10`):** de porcelana (`mst_01`) a ébano profundo (`mst_10`).
  - **6 rampas de ancestralidade:** `elfo_cool`, `anao_ruddy`, `goblin_olive`, `isok_slate`, `isok_tan`, `amurrun_ochre`.
  - **Contraste figura-fundo (pisos reais: Trov `52,6` · Esgotos `49,6` · Capela `60,1`):** todas as 16 rampas têm progressão monotônica estrita. `mst_09` (Capela) e `mst_10` (Trov e Esgotos) ficam próximos à luminância média da pedra e devem receber **gola clara, tecido de contraste ou rim highlight** em personagens de pele muito escura.

### Novas ferramentas no `aseprite-mcp` (branch `straybyte/anatomy-coherence`)
- `check_direction_coherence`: valida deriva de altura, linha dos pés (`feet_y`), variância de massa e simetria espelhada (`E_W`, `SE_SW`, `NE_NW`) exigindo **tanto** `area_delta_pct <= 18%` **quanto** `flipped_iou >= 0,72` (suporta sprites multiframe e sheets em grade).
- `analyze_anatomy_proportions`: mede 5 faixas verticais (cabeça, ombros, cintura, quadril, pernas), solidez, alfa binário, escadas `L-double` e viés de iluminação (detecção de *pillow shading*).
- `create_anatomy_template`: gera `.aseprite` em 8 direções com camada `guide_anatomy` (`opacity=255`, alfa binário limpo) e tags `S..SW`.
- `convert_reference_to_study`: converte pranchas de referência (`background="auto"` para papel antigo) em estudo `80×80` `.png` ou `.aseprite` com guias e camada `draw`.
- `animation_workflow_guide("anatomy")` e `animation_workflow_guide("eight_dir")`.

### Coerência de 8 direções (`anatomy_engine.py`) e templates CLI
- `anatomy_engine.py` agora reporta `mirror_pairs` (`E_W`, `SE_SW`, `NE_NW`, com `flipped_iou`), `mass_variance_pct` e `proportion_bands` (`S`, `E`, `N`).
- `aseprite_bridge.lua` (`mode=anatomy_guide`) e `aseprite_cli.create_anatomy_template` geram templates 8-dir calibrados para qualquer um dos 18 arquétipos e 16 rampas.

### Comandos adicionais e suíte Macaquinhos do Caos
```powershell
python -m tools.art_toolkit fetch-refs 10                                  # Baixa referências abertas (Wikimedia Commons)
python -m tools.art_toolkit study-refs                                     # Gera docs/art_reports/reference_studies_sheet.png
python -m tools.art_toolkit proportions                                    # Resume 18 arquétipos e contraste MST-01..10
python -m tools.art_toolkit anatomy-template out.aseprite tall_slender mst_08
python -m tools.art_toolkit chaos --seed 42 --rounds 120                   # Executa os 5 Macaquinhos do Caos
```

Última execução verificada (`seed=42`, `rounds=120`, **PASS** em `14.011` checagens, `0` falhas):
- `rig_morphology`: `13.806` checagens (`max_ik_stretch_px=0.0`, `max_mirror_y_drift_px=0.0`)
- `equipment_composition`: `96` combinações aleatórias (`0` meio-alfa, `0` pixels soltos)
- `skin_contrast`: `64` checagens (`16` rampas monotônicas)
- `reference_pipeline`: `10` estudos `80×80` convertidos sobre o catálogo de `48` pranchas
- `aseprite_engine`: `7` checagens (Aseprite CLI + `aseprite-mcp` detectando falhas injetadas)
- `vfx_particles`: `28` checagens (auditoria das `11` folhas de `assets/fx/` + `10` presets de partículas + `6` projéteis em loop + injeção de falha)
- Saídas: [chaos_report.md](art_reports/chaos_report.md), [chaos_report.json](art_reports/chaos_report.json), [chaos_monkeys_sheet.png](art_reports/chaos_monkeys_sheet.png) e [chaos_lab.html](art_reports/chaos_lab.html).

---

## 10. Pipeline de Partículas, VFX e Diagnóstico de Simetria 8-Dir

### Ferramentas no `aseprite-mcp` (`aseprite_mcp/tools/vfx.py`)
- `generate_particle_vfx`: **10 presets** determinísticos, alfa binário e contorno escuro opcional em 3 camadas (`vfx_outline`, `vfx_core`, `vfx_particles`): `hit_spark`, `slash_arc`, `fire_burst`, `ice_shatter`, `arcane_pulse`, `blood_splatter`, `poison_cloud`, `shadow_wisp`, `dust_puff`, `heal_motes`.
- `generate_projectile_vfx`: **6 projéteis em loop contínuo (`+X`)** em 3 camadas (`vfx_outline`, `vfx_trail`, `vfx_core`): `fireball`, `arcane_bolt`, `ice_shard`, `shadow_orb`, `poison_glob`, `arrow_trail`.
- `audit_vfx_sheet`: valida alfa binário, limite de cores, margem contra *edge bleed*, curva de energia/dissipação e emenda de loop (`loop_seam_ratio`).
- `export_vfx_strip`: exporta `.aseprite` para tira horizontal `.png` + `.json` (`frames`, `cell_size`, `durations_ms`, `fps`, `pivot`).
- `animation_workflow_guide("vfx")`.

### Auditoria e limpeza de alfa binário dos 11 efeitos reais (`assets/fx/*.png`)
- **11/11 folhas com `0` pixels meio-alfa e `0` *edge bleed*** após `python -m tools.art_toolkit vfx-clean` (dithering ordenado Bayer 4×4 preservando RGB exato e backups originais intactos em `art_src/vfx/`):
  - Já limpos originalmente: `arcane_hit`, `fire_explosion`, `impactos`, `proj_arcane`, `proj_fire`, `slam_dust`.
  - Limpos via Bayer 4×4 (`7.043` px meio-alfa → **`0`**) + fontes `.aseprite` multiframe em `art_src/aseprite/vfx/`: `heal_rise.png` (`3.629 → 0`), `mana_spring.png` (`2.459 → 0`), `ice_burst.png` (`712 → 0`), `proj_dark.png` (`197 → 0`), `proj_ice.png` (`46 → 0`).
  - Comparativo visual antes/depois: [vfx_cleanup_before_after.png](art_reports/vfx_cleanup_before_after.png) · Métricas: [vfx_cleanup_report.json](art_reports/vfx_cleanup_report.json).
- **Pacote editável de estudos VFX:** `art_src/aseprite/vfx_studies/` (`12` efeitos `.aseprite` + `.png` + `.json`, **12/12 válidos**), inspecionável em [vfx_contact_sheet.png](art_reports/vfx_contact_sheet.png) e [vfx_lab.html](art_reports/vfx_lab.html).

### Diagnóstico de Simetria 8-Dir (`symmetry_diagnostic.png`)
- Comando: `python -m tools.art_toolkit symmetry-diag`
- Compara `E_W`, `SE_SW` e `NE_NW` (original × espelhado × diff verde/magenta/ciano) para `human`, `human_f`, `isok`, `isok_f`, `elfo` e `anao` sem modificar nenhum sprite de produção.
- Resultado: a assimetria `NE_NW` (`IoU 0,634–0,683` alinhado por base-centro) reflete majoritariamente contrapposto natural de pernas e ombros na pose de costas.
- Saída visual: [symmetry_diagnostic.png](art_reports/symmetry_diagnostic.png).
