# Licenças de componentes

| Componente | Licença ou condição |
| --- | --- |
| Python 3 e SQLite | PSF License e domínio público, respectivamente |
| Pillow 12.2.0 | MIT-CMU/HPND, conforme os avisos do wheel |
| React, React DOM, Scheduler, Vite, esbuild, Rollup, PostCSS, tinyglobby, fdir, picomatch, nanoid, csstype e definições @types instaladas | MIT |
| Lucide React e picocolors | ISC. Lucide mantém os avisos de ícones derivados do Feather |
| source-map-js e pywebview | BSD-3-Clause |
| TypeScript e Playwright opcional | Apache-2.0 |
| FFmpeg/FFprobe | LGPL-2.1-or-later na base. O binário Debian validado usa a opção --enable-gpl e libx264. Consulte `ffmpeg -L` e os avisos da distribuição efetivamente usada |
| Flite | Avisos permissivos BSD/MIT do projeto e condições das vozes da distribuição |
| DejaVu Sans e Arial | Bitstream Vera e respectivos avisos para DejaVu. Termos da Microsoft para Arial no Windows |
| Ollama | MIT para o runtime. Cada modelo traz termos próprios |
| GTK, WebKitGTK, WebView2 e Chromium | Runtimes externos, sujeitos aos avisos dos builds instalados |

O pacote de código-fonte inclui composições e MP4 gerados pelo projeto. Binários de terceiros e modelos são instalados separadamente. Para redistribuir um instalador com codecs, runtimes ou modelos, revise o conjunto efetivamente empacotado, inclusive eventuais condições de patentes de codecs.

## Narração em português

Piper 1.9.2 usa GPL-3.0-or-later. A integração local o chama como processo separado. As dependências Python verificadas para essa opção incluem ONNX Runtime e pathvalidate sob MIT, NumPy com avisos BSD-3-Clause, 0BSD, MIT, Zlib e CC0-1.0 conforme o wheel, packaging sob Apache-2.0 ou BSD-2-Clause, FlatBuffers sob Apache-2.0 e protobuf sob BSD-3-Clause. Confira também os avisos agregados dos wheels. O cartão da voz pt_BR-faber-medium declara CC0 para o conjunto de dados e informa o uso de um modelo base Hi-Fi TTS. Revise os termos do modelo base e da voz antes de redistribuir os pesos. A entrega inclui o áudio sintetizado e nenhuma cópia dos pesos. [Cartão da voz usada](https://huggingface.co/rhasspy/piper-voices/blob/main/pt/pt_BR/faber/medium/MODEL_CARD)

## Demonstração Tartaruga 3D

O Blender 4.3.2 foi usado para criar a cena e renderizar os quadros. O código-fonte do Blender é distribuído sob GPL, com avisos próprios para componentes incorporados. O ZIP do SaryEditor inclui a cena original e o vídeo, sem o programa Blender ou ativos de terceiros.

## Poly Haven e ambientCG

Cada item registra a página de origem e o identificador de licença `CC0-1.0`. O manifesto e o arquivo `LICENSES.txt` acompanham o pacote de biblioteca. O crédito **Poly Haven** aparece junto dos resultados e do acervo. O uso da API segue termos próprios do provedor. [Licença Poly Haven](https://polyhaven.com/license) · [Termos da API Poly Haven](https://github.com/Poly-Haven/Public-API/blob/master/ToS.md) · [Licença ambientCG](https://docs.ambientcg.com/license/)

## Acervo Quaternius

Os arquivos distribuídos em `assets/quaternius/` são modelos CC0 do Quaternius. As origens e os espelhos usados estão fixados no manifesto. Os objetos da demonstração “A aranha e o passarinho” foram criados proceduralmente no próprio SaryEditor. [Inventário dos modelos](assets/quaternius/README.md)

## Peças de cenário e objetos procedurais

As peças Kenney distribuídas em `assets/kenney/` são CC0. Os GLBs criados na geração têm origem SaryEditor e são identificados como gerados no workspace. [Inventário das peças de cenário](assets/kenney/README.md)
