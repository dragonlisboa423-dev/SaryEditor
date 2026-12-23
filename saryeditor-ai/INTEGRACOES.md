# Integrações

## Código e composição

O projeto contém título, proporção, FPS, trilha, volume e cenas ordenadas. Cada cena guarda duração, texto, legenda, cor e composição. Vídeos importados também têm ponto de entrada e velocidade. As composições leaf, graph e motion são funções Pillow em RENDERERS, no módulo engine. O gráfico demonstrativo usa a função fixa y = x².

No editor JavaScript e TypeScript, use `export default { ... };` com um objeto JSON. Em Python, use `PROJECT = {...}` com valores literais. O projeto Sary é JSON. Funções, expressões, importações e chamadas de sistema ficam fora do formato. A árvore sintática do Python e o JSON são validados antes de aplicar a composição. Os módulos render e ai encapsulam FFmpeg e Ollama.

## Mídia e exportação

A biblioteca aceita PNG, JPEG, WebP, MP4, MOV, MKV, WebM, WAV, MP3, Ogg, FLAC e M4A. Cada recurso tem um identificador local e pode registrar licença e favorito.

MP4 usa H.264/AAC, WebM usa VP9/Opus, GIF usa uma paleta otimizada, sequência PNG é entregue em ZIP e WAV usa PCM. A exportação visual oferece 360p, 720p, 1080p, 1440p e 4K conforme o formato. Em retrato, a seleção corresponde ao lado curto. GIF usa 640 px de largura e 12 FPS. SRT exporta as legendas com os tempos da linha do tempo. O compositor insere legendas nos quadros procedurais e nas imagens. Use o SRT externo para vídeo importado.

A exportação sintetiza narração com Flite em inglês e Piper em português, com velocidade da fala ajustável por cena. A fala é preenchida com silêncio ou cortada na duração da cena. O áudio original do vídeo é usado quando a cena não tem narração. A trilha se repete pelo tempo do projeto e tem ajuste de volume. A prévia reproduz mídia importada e trilha. A fala sintetizada pode ser conferida na exportação.

## Persistência e execução

O programa grava em .sary/ por padrão. SQLite usa transações e WAL, mantém até 100 versões anteriores por projeto e registra fila, progresso e falhas. Trabalhos ativos no fechamento são marcados como interrompidos no reinício. Cada exportação publica o arquivo final por renomeação ao concluir.

**Configurações → Baixar backup do workspace** reúne uma cópia consistente do banco, mídias e exportações presentes. Para restaurar, extraia em uma pasta nova e execute `python -m studio --data <pasta>`. Projetos com mídia usam o backup para transportar os arquivos. O formato Sary exportado contém a composição procedural.

A aplicação local usa loopback. A instância Cloud usa a prévia autenticada. Filas executam uma tarefa por vez em subprocessos FFmpeg com argumentos sem shell e suporte a cancelamento. A integração Ollama usa loopback sem proxy e sem redirecionamento. O isolamento da execução de código geral e cotas configuráveis de CPU e RAM estão pendentes.

## Catálogo de recursos 3D

O adaptador do Poly Haven usa `/assets`, `/info/{id}` e `/files/{id}`, incluindo as dependências relativas de modelos. O adaptador do ambientCG usa `/api/v3/assets`, com filtros de tipo e paginação. As solicitações identificam o SaryEditor. O servidor guarda metadados por 12 horas, usa uma fila de download por workspace, limita o lote a 12 variantes e respeita `Retry-After`. A interface lista opções publicadas pelo provedor.

A variante é identificada por origem, identificador e formato/resolução. A mesma variante e arquivos compartilhados já concluídos são reutilizados. Arquivos parciais têm diretórios temporários, e o catálogo é publicado somente após os arquivos completos. O ZIP contém `manifest.json`, `LICENSES.txt`, prévias disponíveis e os arquivos com seus caminhos relativos. O backup do workspace inclui o catálogo e os arquivos locais associados.

Cada cena pode referenciar um modelo, um material e um HDRI. O Ollama recebe uma lista limitada de recursos locais por cena e a aplicação valida os IDs e categorias retornados antes de salvar. O Blender recebe apenas os caminhos preparados pelo SaryEditor, é iniciado com a execução automática desabilitada e usa um diretório temporário para preparar arquivos. O importador de composição verifica os caminhos e limites dos ZIPs antes de extrair formatos de mídia reconhecidos. A composição atual produz um PNG para o fluxo de edição existente. As referências 3D continuam no projeto para futuras composições.

## Geração e reaproveitamento de modelos

O endpoint `POST /api/generate/video` enfileira a descrição do vídeo. O planejamento consulta uma lista curta do acervo local, com base nos nomes e nas etiquetas. O Ollama recebe um esquema limitado a cenas, objetos, formas, materiais, posições e movimentos. O servidor valida os limites e converte as referências do plano em caminhos locais. O Blender executa um script do próprio SaryEditor com a execução automática desabilitada. O FFmpeg codifica os quadros e registra o MP4 em um projeto para edição.

Objetos novos compostos de formas são exportados em GLB e cadastrados com origem SaryEditor no workspace. A criação atual representa até quatro objetos por cena, com até 12 formas por objeto procedural. O motor anima movimentos e câmera predefinidos. A renderização tem 640 × 360, 12 fps e duração de 4 a 8 segundos.

A biblioteca Quaternius e Kenney é instalada localmente ao iniciar. Arquivos compartilhados são registrados por conteúdo e reaproveitados. A cidade pode incluir peças Kenney preparadas diretamente do acervo. Os manifestos de cada pacote incluem a origem e o endereço fixado da cópia usada.
