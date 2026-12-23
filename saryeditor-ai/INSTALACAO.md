# Instalação

## Pré-requisitos

- Python 3.12, Node.js 22 ou 24 e npm.
- FFmpeg e FFprobe no PATH. Use um build com libx264, libvpx-vp9, libopus e AAC para os formatos correspondentes.
- O filtro Flite é necessário para a narração em inglês. Confira com `ffmpeg -filters`.
- DejaVu Sans no Linux ou Arial no Windows. Pillow fornece uma fonte de reserva.

No Linux, execute `bash scripts/setup.sh`. No Windows, abra o PowerShell no projeto e execute `powershell -File scripts/setup.ps1`. Os scripts criam o ambiente Python, instalam dependências, compilam o frontend e executam a suíte. Depois, execute `.venv/bin/python -m studio` no Linux ou `.\.venv\Scripts\python.exe -m studio` no Windows. Abra `http://127.0.0.1:3000`. Use `--port` para trocar a porta e `--data` ou `SARY_DATA` para escolher a pasta do workspace.

## Janela desktop

O Linux precisa de GTK/WebKitGTK e PyGObject acessível ao Python usado, ou de um backend Qt compatível com pywebview. No Windows, instale o WebView2 Runtime. Instale `requirements-desktop.txt` no ambiente virtual e acrescente `--desktop` ao comando de inicialização. A janela abre uma porta de loopback livre.

## Ollama

Instale o Ollama, baixe um modelo local com licença adequada e inicie o servidor em `127.0.0.1:11434` com `OLLAMA_NO_CLOUD=1`. No estúdio, abra **Prompt**, clique em **Buscar modelos locais**, selecione o modelo e descreva o vídeo em português ou inglês. O resultado precisa satisfazer o schema do estúdio antes de virar um projeto editável.

## Verificação

    npm run build
    python -m unittest discover -s tests -v
    python -m scripts.render_demos
    ffprobe -v error -show_entries format=duration demos/sinal-de-valor/video.mp4

O teste funcional usa Playwright para Python e Chromium. Com o servidor local ativo, execute `SARY_CHROMIUM=/usr/bin/chromium python tests/browser.py`. Configure `SARY_TEST_URL` se usar uma porta diferente.

## Voz em português

Instale `requirements-voice.txt` no mesmo ambiente Python. Obtenha uma voz de português brasileiro e o arquivo de configuração adjacente. O ambiente de testes usou pt_BR-faber-medium. Salve `pt_BR-faber-medium.onnx` e `pt_BR-faber-medium.onnx.json` na mesma pasta e defina `SARY_PIPER_PT` com o caminho absoluto para o ONNX antes de iniciar. No estúdio, escolha **Português · Piper** em **Voz**. Se os dois arquivos estiverem em `~/.local/share/saryeditor/voices/`, o editor os detecta automaticamente. Sem Piper configurado, o editor usa **eSpeak NG** em português brasileiro se o executável `espeak-ng` estiver no PATH. No Codespaces, instale o FFmpeg e a voz alternativa com `sudo apt-get update && sudo apt-get install -y ffmpeg espeak-ng`. O runtime local usa CPU e desativa eventos de telemetria do ONNX Runtime.

Na geração dos demos, SaryQuest usa Piper em português e Sinal de Valor usa Flite em inglês. Para renderizar um único demo use `python -m scripts.render_demos --project saryquest`, trocando o identificador quando necessário. Os arquivos da voz e seus termos estão no [repositório de vozes do Piper](https://huggingface.co/rhasspy/piper-voices/tree/main/pt/pt_BR/faber/medium).

## Biblioteca offline e composição 3D

A primeira busca e o primeiro download exigem acesso HTTPS aos provedores e aos CDNs devolvidos pelas APIs. Os hosts iniciais são `api.polyhaven.com`, `cdn.polyhaven.com`, `dl.polyhaven.org` e `ambientcg.com`. Redes gerenciadas podem exigir liberação dos hosts de redirecionamento de cada download. As duas integrações usam endpoints públicos.

O catálogo e os arquivos completos persistem em `resources/` dentro da pasta de dados (`.sary/` por padrão ou o caminho fornecido por `--data`). Para manter o acervo entre instalações, preserve essa pasta ou restaure o backup do workspace na mesma estrutura. A exportação ZIP da biblioteca serve para transportar os arquivos e seus metadados. Quando o download da miniatura estiver disponível, ela também é preservada no acervo local.

Para gerar imagens com modelos, materiais e HDRIs, instale o Blender 4.x no PATH. A composição usa Cycles em CPU e habilita Open Image Denoise quando o build do Blender oferece suporte. O PNG entra na aba **Mídia** e pode ser adicionado à linha do tempo. A seleção por IA exige um modelo local no Ollama e pelo menos um recurso baixado.

Para verificar as APIs em uma biblioteca temporária com downloads pequenos, execute `.venv/bin/python -m scripts.check_live_resources`. O teste exige um download de cada origem e reabre os arquivos com acesso aos provedores desabilitado antes de verificar o ZIP. Para incluir a seleção real com o Ollama, acrescente `--ollama-model` seguido do nome de um modelo já instalado.

## Testar a narração

Em **Voz**, escreva o texto e clique em **Ouvir narração**. Em projetos existentes, **Usar legenda como narração** copia a legenda da cena. A prévia e MP4, WebM e WAV usam o mesmo mecanismo de síntese.

Com o servidor ativo e o Playwright instalado, execute `SARY_CHROMIUM=/usr/bin/chromium .venv/bin/python tests/browser_audio.py`. Para testar a voz portuguesa, acrescente `SARY_TEST_VOICE=pt` ao comando. Use um workspace de teste, pois o script cria um projeto e uma exportação.

## Gerar vídeo 3D local

Instale o Blender, FFmpeg e FFprobe no PATH. No Codespaces, use `sudo apt-get update && sudo apt-get install -y blender ffmpeg espeak-ng`. Inicie o SaryEditor e abra **Geração**. Descreva a cena, escolha de 4 a 8 segundos e clique em **Gerar vídeo**. O resultado fica disponível para assistir, baixar ou abrir em **Edição**.

Para criar objetos que o acervo ainda não tem, inicie o Ollama no mesmo ambiente com um modelo baixado. A opção **Agente local → Automático** usa um modelo local quando encontra um. Use **Buscar modelos no Ollama** para escolher um modelo específico. Sem Ollama, os cenários predefinidos e os modelos do acervo continuam disponíveis. A fala precisa de Piper ou eSpeak NG em português, ou Flite em inglês.
