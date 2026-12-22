# SaryEditor AI

Estúdio audiovisual local para criar projetos editáveis e exportar vídeo com FFmpeg. A primeira versão inclui composição procedural, prévia, linha do tempo, biblioteca de mídia, editor declarativo e fila de renderização. React e TypeScript formam a interface. Python serve o app localmente e opera o motor. A janela desktop opcional usa pywebview.

| Sistema | Preparar e testar | Iniciar |
| --- | --- | --- |
| Linux | `bash scripts/setup.sh` | `.venv/bin/python -m studio` |
| Windows | `powershell -File scripts/setup.ps1` | `.\.venv\Scripts\python.exe -m studio` |

Abra `http://127.0.0.1:3000`. Veja os pré-requisitos e as opções de janela desktop e Ollama no [guia de instalação](INSTALACAO.md).

## Fluxo de edição

1. Escolha um demonstrativo em **Modelos** ou crie um projeto.
2. Selecione um clipe e edite título, duração, cor e legenda no **Inspetor**. Arraste clipes para reordenar. Clique na régua e use a tesoura para dividir.
3. Importe vídeo, imagem ou áudio na biblioteca. Use **Voz** para selecionar a trilha e editar a narração.
4. Em **Código**, edite a declaração e clique em **Validar e aplicar**. O console apresenta diagnósticos.
5. Em **Exportar**, escolha formato e resolução. A fila oferece cancelamento, novas tentativas e download quando o arquivo estiver pronto.

Espaço alterna a reprodução. As setas esquerda e direita navegam entre cenas. Ctrl/⌘+Z desfaz e Shift+Ctrl/⌘+Z refaz. As bordas internas redimensionam os painéis.

## Projetos demonstrativos

| Projeto | Linha do tempo | Código | Roteiro | Vídeo |
| --- | --- | --- | --- | --- |
| SaryQuest · Fotossíntese | [Projeto](demos/saryquest/projeto.sary) | [Python](demos/saryquest/animacao.py) | [Roteiro](demos/saryquest/roteiro.md) | [MP4 narrado em português](demos/saryquest/video.mp4) |
| Trilhume · A função quadrática | [Projeto](demos/trilhume/projeto.sary) | [Python](demos/trilhume/animacao.py) | [Roteiro](demos/trilhume/roteiro.md) | [MP4](demos/trilhume/video.mp4) |
| Sinal de Valor · Motion graphics | [Projeto](demos/sinal-de-valor/projeto.sary) | [Python](demos/sinal-de-valor/animacao.py) | [Roteiro](demos/sinal-de-valor/roteiro.md) | [MP4 narrado em inglês](demos/sinal-de-valor/video.mp4) |

O teste adicional [Tartaruga 3D](demos/tartaruga-3d/README.md) inclui a cena Blender editável, o script procedural e o MP4.

Recrie os três demos do estúdio com `python -m scripts.make_demos` e `python -m scripts.render_demos`. Veja [Integrações](INTEGRACOES.md) para arquitetura, formatos e dados locais, [Licenças](LICENCAS.md) para dependências e [Progresso](PROGRESSO.md) para validação e pendências.

## Recursos 3D

Abra **Recursos → Buscar online**, selecione Poly Haven ou ambientCG e filtre por modelo, textura PBR ou HDRI. Escolha a resolução e o formato e adicione as variantes ao lote. A aba **No computador** reúne os arquivos baixados, a origem e a licença de cada item. Ela também exporta um item ou a biblioteca inteira como um ZIP com manifesto.

Use **Importar para a cena** para associar o recurso à cena ativa. O Inspetor pode renderizar esses recursos como uma imagem no Blender e enviá-la à biblioteca de mídia do editor. Em **Prompt**, o Ollama pode selecionar recursos já baixados para uma cena ou durante a criação do roteiro.

## Geração procedural de vídeo 3D

Em **Prompt**, use **Gerar vídeo 3D** para renderizar a cena de uma aranha subindo em uma árvore, com passarinho opcional. O editor cria o MP4 com o Blender e deixa o vídeo pronto para abrir na linha do tempo. **Gerar roteiro** continua disponível para planejar outros vídeos com Ollama. [Ver o MP4 de exemplo](demos/aranha-na-arvore/video.mp4)

A biblioteca inclui 176 modelos Quaternius CC0 de cinco pacotes de natureza e animais. Eles aparecem em **Recursos → No computador** e podem ser usados offline. [Manifesto e fontes](assets/quaternius/README.md)
