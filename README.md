# Stray Byte Studios | Aseprite & PixelLab Toolkit

Extraído de Alikhann 4a46b6a. Inclui os scripts Python e Lua, o perfil de arte, o rig em oito direções, sockets, ferramentas de paleta e QA. Os servidores MCP, executáveis, credenciais e recursos do jogo são externos.

## Uso local

Na raiz do repositório, com Python em um ambiente virtual e Aseprite no PATH, execute

    python -m pip install -r requirements.txt
    python -m unittest discover -s tools/art_toolkit -t . -v

O módulo tools.art_toolkit usa a CLI do Aseprite. Os scripts Lua também servem para fluxos com MCP do Aseprite. Confira os parâmetros de cada script antes de executar. Consulte tools/art_toolkit/ARCHERY.md para a animação esquelética.

O cliente tools/pixellab/pl.py usa PIXELLAB_API e PIXELLAB_TOKEN do ambiente. Configure um endpoint confiável antes de definir o token. O endereço padrão é um relay local. Gerações podem consumir créditos.

## Integração com Alikhann

Para testar com arte real, use uma cópia descartável do projeto com estas pastas sob tools/. A suíte detecta project.godot na raiz e habilita os testes de integração. Alguns testes geram arquivos. Mantenha os originais em controle de versão.
