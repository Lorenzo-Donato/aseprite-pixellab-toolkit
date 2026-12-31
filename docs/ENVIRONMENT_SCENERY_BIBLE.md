# Bíblia de Cenário, Flora, Lavouras, Alimentos & Montanhas Entráveis — Alikhann

Documentação técnica e artística do pipeline de cenário e objetos de ambiente de Alikhann (`aseprite-mcp` + `tools/art_toolkit` + Godot 4.7.2).

## 1. Regras de Arte (compatíveis com `tools/arte_confere.py`)

- **Paletas oficiais:** todas as rampas partem de `art_src/aseprite/lib.lua` com contorno escuro `#131019` (`M.INK`).
- **Alfa binário estrito (`0` ou `255`):** zero semitransparência.
- **Zero pixels órfãos:** checagem de 8 vizinhos garante que nenhum ponto solto entre em `assets/objects/` ou `assets/icons/food/`.
- **Orçamento de cor:** objetos `<= 36` cores únicas; ícones de alimento `28×28` `<= 16` cores com margem transparente `>= 1px`.
- **Zero ciano fora de mana:** neve de montanha e de pinheiros usa rampa azul-acinzentada (`#647494`..`#F6F9FD`), nunca disparando o detector de ciano de `arte_confere.py`.

## 2. Arquitetura de Montanhas Gigantes Entráveis

Inspirada em `covil` e `arcada` (`data/objects.json`), cada montanha entrável combina:
1. **Maciço rochoso 3/4** com boca escura recuada (`max(r,g,b) <= 32` em `>= 50%` da garganta central).
2. **3 caixas sólidas (`boxes`)** em `data/objects.json`:
   - Parede esquerda
   - Parede direita
   - Parede traseira (fundo da caverna)
3. **Corredor central livre de 52–56 px:** garante 1 coluna inteira de `AStarGrid2D` livre mesmo após o `.grow(8.0)` de colisão.
4. **Portal `Interactable("exit")`** posicionado dentro da boca escura via `SceneryFx.spawn_mountain_entrance()`.
5. **Fade suave automático:** quando o jogador entra na boca ou atrás da encosta, o sprite reduz `self_modulate.a` para `0.45` e emite `mountain_entered(oid, pos)`.

## 3. Catálogo (36 Assets `.png` + `.aseprite`)

| Categoria | Qtd | Destino no Jogo | Notas |
|---|---|---|---|
| Árvores & Pomar | 8 | `assets/objects/` | `arvore_macieira`, `arvore_macieira_colhida`, `arvore_pereira`, `arvore_figueira`, `arvore_carvalho`, `arvore_salgueiro`, `pinheiro_neve`, `arvore_outono` |
| Lavouras & Cestas | 8 | `assets/objects/` | `lavoura_trigo_maduro`, `lavoura_abobora`, `lavoura_repolho`, `lavoura_cenoura`, `lavoura_vinha`, `lavoura_milho`, `cesta_frutas`, `caixa_legumes` |
| Montanhas & Escarpas | 5 | `assets/objects/` | `montanha_caverna`, `montanha_mina`, `montanha_taltaria` (entráveis), `montanha_pico`, `escarpa_rocha` |
| Frutas, Legumes & Alimentos | 15 | `assets/icons/food/` | `28×28`, estilo `icones.lua` (`fruta_*`, `legume_*`, `colheita_*`, `cesta_colheita`) |

## 4. Cânone (`docs/CANON.md` rev. 2)

| Elemento | Estado |
|---|---|
| `Taltaria` (caverna ao lado da Cascata Arcana) | Nome `CANON`; arte/layout da fenda `PROTOTYPE` |
| `Grapia` (floresta de pinheiros) | Nome `CANON`; `pinheiro_neve` `PROTOTYPE` |
| Pomar, lavouras, alimentos, mina dos anões e cavernas | `PROTOTYPE` (prontos para uso em fases sem alterar cânone ou diálogos) |

## 5. API `aseprite-mcp` (`aseprite_mcp/tools/environment.py`)

- `generate_tree_sprite(...)`
- `generate_crop_sprite(...)`
- `generate_produce_icon(...)`
- `generate_mountain_structure(...)`
- `audit_environment_asset(...)`
- Guia: `animation_workflow_guide("environment_assets")`

## 6. CLI do Toolkit (`tools/art_toolkit`)

```powershell
python -m tools.art_toolkit environment-qa
python -m tools.art_toolkit environment-export
python -m tools.art_toolkit chaos --seed 42 --rounds 120
```

Validação: **Macaquinho #18 (`environment_scenery_qa`)** testa árvores (full/colhida), lavouras (4 estágios), 15 ícones `28×28`, 5 montanhas (com corredor caminhável), export `.aseprite`, injeção de falhas (alfa quebrado, pixel órfão, ciano indevido, caixa bloqueando a boca da caverna), integridade de `data/objects.json` / `data/environment.json` e todos os 36 PNGs exportados.

## 7. Integração Godot 4.7.2

- Dados: `data/objects.json` (+21 objetos) e `data/environment.json` (15 alimentos, 9 colheitáveis, 3 montanhas entráveis, 5 biomas).
- Nó: `scripts/world/scenery_fx.gd` (`class_name SceneryFx extends Node2D`), montado por `LevelChunk.build(to)`.
- Suíte: `tests/suites/cenario.gd`.
