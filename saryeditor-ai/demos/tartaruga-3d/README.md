# Tartaruga 3D

Uma tartaruga estilizada caminha por um cenário verde-mar. A cena contém carapaça de placas modeladas, quatro patas animadas em pares diagonais, movimento de cabeça e cauda, câmera ortográfica em acompanhamento e três luzes de área.

- [Vídeo renderizado](tartaruga.mp4)
- [Cena editável no Blender](tartaruga.blend)
- [Código-fonte procedural](cena.py)

O arquivo Blender inclui a geometria, os materiais e os quadros-chave. Abra a cena no Blender 4.3 ou renderize-a pelo terminal. O estúdio SaryEditor AI pode editar o MP4 como mídia importada. A criação e a edição da geometria acontecem no Blender.

## Reproduzir o render

Na raiz do projeto, com Blender e FFmpeg instalados:

    blender -b -t 3 --python-exit-code 1 --python demos/tartaruga-3d/cena.py -- --output demos/tartaruga-3d --frames demos/tartaruga-3d/frames
    ffmpeg -framerate 12 -start_number 1 -i demos/tartaruga-3d/frames/%04d.png -vf "format=yuv420p,nlmeans=s=6:p=7:r=11" -c:v libx264 -crf 17 -pix_fmt yuv420p -movflags +faststart demos/tartaruga-3d/tartaruga.mp4

Os quadros intermediários são dispensáveis para abrir a cena e reproduzir o MP4. O vídeo final tem quatro segundos, 640 × 360 e 12 quadros por segundo, sem faixa de áudio.

## Resultado do teste

O Blender 4.3.2 reabriu a cena e confirmou um deslocamento de 2,6 unidades entre os quadros inicial e final. Os 48 quadros foram renderizados com Cycles em CPU. FFprobe confirmou H.264 em 640 × 360 a 12 fps. O SaryEditor importou o MP4 e exportou com sucesso o trecho de 1 a 3 segundos.
