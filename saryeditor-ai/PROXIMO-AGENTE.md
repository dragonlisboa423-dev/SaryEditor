# Próxima sessão

O repositório do SaryEditor AI está em /workspace/saryeditor-ai. Leia AGENTS.md, PROGRESSO.md e INTEGRACOES.md e compare com git status antes de editar. As instalações locais e dados de teste são ignorados pelo Git. A fonte, os manifestos e os MP4 demo são versionados.

## Validação de continuidade

1. Rode npm run build e python -m unittest discover -s tests -v. Para incluir o teste de narração em português, instale requirements-voice.txt e configure SARY_PIPER_PT segundo INSTALACAO.md.
2. Inicie o estúdio em loopback e rode tests/browser.py com Playwright e Chromium.
3. Abra os três projetos e confira duração e streams de cada MP4 com FFprobe. Os projetos com fala precisam do motor e da voz correspondentes para regeneração.
4. Valide a janela pywebview com backend GTK/WebKit funcional no Linux e WebView2 no Windows. Execute a configuração PowerShell em um Windows real antes de declarar suporte verificado.

## Implementação pendente

- Configure um Ollama em loopback com um modelo local licenciado, exercite geração em português e inglês e teste a regeneração de uma única cena. Preserve a validação do schema entre saída do modelo e editor.
- Projete o executor de código de finalidade geral com separação de processos e isolamento comprovado em cada plataforma. Cubra leitura de arquivos fora do workspace, acesso à rede, exaustão de recursos, cancelamento e remoção de parciais.
- Expanda o compositor e implemente as integrações Manim, Blender e transcrição local. Trate cada runtime como dependência opcional e registre licenças, testes e falhas concretas.
- Continue a evolução da linha do tempo, perfis de marca e distribuição descrita em PROGRESSO.md. Mantenha os modelos e binários de mídia fora do pacote de fonte.

## Biblioteca de recursos

Valide um download pequeno de cada provedor quando os endpoints e redirecionamentos estiverem acessíveis. Depois reinicie o estúdio e reabra o recurso pela aba **No computador** com a rede desativada. Use um modelo Ollama local para confirmar a seleção por cena com o acervo real.

Para regressões de áudio, rode `tests/browser_audio.py` em um servidor com workspace de teste. O teste do Piper Faber exige o ONNX e a configuração; o eSpeak NG cobre o fluxo de voz brasileira quando esses arquivos estão ausentes.

Antes de estender a geração 3D para outros prompts, adicione novos planos declarativos e valide o MP4 gerado em cada situação. O exemplo da aranha já passa pelo Blender, fila, importação e reprodução no Chromium.

A geração genérica usa `studio/scene_agent.py` para validar um plano e `studio/blender_scene_agent.py` para renderizá-lo. Valide novos ambientes com um MP4 real e verifique se os GLBs novos aparecem e são reutilizáveis no acervo.
