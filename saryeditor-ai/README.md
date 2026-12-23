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

## Geração de vídeo

O SaryEditor abre em **Geração**. Descreva a cena, escolha a duração e clique em **Gerar vídeo**. A tela mostra o progresso do Blender, permite assistir e baixar o MP4 e tem a ação **Abrir na edição** para trabalhar na linha do tempo.

O agente usa um modelo local do Ollama para escolher modelos compatíveis com o pedido e montar novos objetos com geometria declarativa quando o acervo não tiver um molde. Os objetos criados ficam disponíveis no **Acervo** em GLB. A composição usa cenários de floresta, recife, deserto, montanhas, cidade, espaço e estúdio. Cenários e modelos conhecidos também funcionam sem um agente conectado.

O catálogo offline inclui 176 modelos Quaternius e 11 peças Kenney. [Quaternius](assets/quaternius/README.md) · [Kenney](assets/kenney/README.md)

[Animação original da floresta](demos/aranha-na-arvore/video.mp4) · [Demonstração do acervo e de um molde criado](demos/recife-agente/README.md)
