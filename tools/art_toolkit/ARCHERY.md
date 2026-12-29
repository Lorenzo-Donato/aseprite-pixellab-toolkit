# Arquearia

Ajuste as 12 poses em `KEYS` de `archery.py`. A rotação e a inclinação do tronco,
a altura de cada ombro e os alvos das mãos orientam a cinemática inversa de
cada braço em `tools/rig/rig.py`. Os pés mantêm a base da guarda.
As poses 0–6 levam a corda até o rosto, a 7 solta a flecha e as poses 8–11
acompanham o disparo e voltam à base.

## Gerar e verificar

Na raiz, com o ambiente de arte ativo, regenere após mudanças nas poses
ou nos sprites de origem de duas mãos.

```sh
python -m tools.art_toolkit archery
godot --headless --import
python -m unittest tools.art_toolkit.test_archery
godot --headless --path . --fixed-fps 60 tests/tests.tscn -- mira_esqueletica
python -m tools.art_toolkit archery-aseprite
```

Cada camada de `assets/archery` mede 960 × 640, com células de 80 × 80.
As linhas são S, SE, E, NE, N, NO, O e SO. Mantenha os atlas e
`data/archery.json` da mesma geração para alinhar cabeça, empunhadura e corda.

A prévia editável do arco curto está em `art_src/aseprite/arquearia.aseprite`.
Ative **Esqueleto • guia** para conferir cotovelos e ombros.
O último comando grava outra cópia em `builds/arco/arquearia.aseprite`
ou no caminho indicado como argumento. Retoques na prévia não voltam
automaticamente para o jogo. Transfira os ajustes para as poses ou texturas
de origem antes de regenerar.

## Gravar com o Godot

A primeira cena amplia uma direção de cada vez e exibe as oito embaixo.
A segunda repete o duelo do Caçador no Aqueduto.

```sh
godot --path . --fixed-fps 60 --write-movie builds/arco/mira.avi -- --dev=dev_mira
godot --path . --fixed-fps 60 --write-movie builds/arco/duelo.avi -- --dev=dev_bot --aqueduto --origin=cacador --weapon=arco_curto --target-lv=14 --seed=121004
```
