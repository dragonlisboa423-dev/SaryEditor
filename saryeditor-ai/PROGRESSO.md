# Progresso do SaryEditor AI

## Concluído na primeira versão

- Fases 1–2. Interface React/TypeScript, API Python, banco SQLite, três composições Pillow e renderização FFmpeg/FFprobe. O editor aceita declarações JSON, JS, TS e Python literal. Prévia, importação, exportação do código, números de linha, destaque e diagnóstico estão conectados ao motor.
- Fase 4. Linha do tempo com faixas de vídeo, áudio e legendas, seleção, reordenação, corte, divisão, ajuste da duração e velocidade de vídeo importado. Inspetor, desfazer/refazer, histórico de revisões e recuperação pelo banco.
- Fase 5. Legendas editáveis e SRT, trilha, volume, síntese Flite em inglês e Piper em português. Voz local opcional com duração ajustada à cena.
- Fase 6. Composições demonstrativas de folha, parábola e motion graphics. Os três demos incluem manifesto, fonte, roteiro e MP4.
- Fase 7. Fila persistente com múltiplas submissões, progresso, cancelamento, repetição, histórico e recuperação de trabalhos interrompidos. Backup do banco, mídias e exportações.
- Fase 8. Scripts de build e setup, documentação, suíte automatizada e teste funcional no Chromium. O Git registra a evolução dentro da pasta do projeto.

## Parcial

- **Prompt para vídeo.** Integração com o endpoint local do Ollama, seleção de modelos e validação de storyboard. A geração com pesos reais ainda precisa de verificação end-to-end. O agente planeja cenas dentro dos três tipos existentes. Revisão automática de vídeo, correção de código por IA, regeneração por cena e ingestão de documentos estão pendentes.
- **Editor.** Três faixas representam a composição sequencial, sua trilha e legendas. Sobreposição arbitrária de clipes, faixa gráfica separada, crop, posição, rotação, opacidade, keyframes e transições estão pendentes.
- **Produção.** Uma fila aceita vários projetos. A prévia desenha quadros em baixa resolução. Cache de cenas renderizadas, proxies persistentes, perfis de desempenho, análise de GPU/VRAM/RAM, seleção de pasta por render e monitoramento de recursos estão pendentes.
- **Ciência e motion.** Os motores atuais produzem três famílias de visuais. Os outros tipos de visualização, simulações, modelos físicos e editor de animações ainda não foram implementados. Os demos tratam conteúdo ilustrativo e devem passar por revisão pedagógica antes de uso didático.
- **Áudio e mídia.** Legendas de vídeo importado usam SRT externo. A narração é sintetizada na exportação. Whisper, alinhamento automático, normalização, redução de ruído, brand profiles e um catálogo completo de formatos estão pendentes.
- **Distribuição.** A versão navegador local foi validada no Linux. A janela pywebview, o script Windows e um instalador nativo ainda precisam de validação em plataformas correspondentes. O código da janela usa loopback e mantém a interface React.

## Bloqueios e decisão de arquitetura

- O Cloud rejeitou o mapeamento de UID para uma sandbox aninhada Bubblewrap. O editor valida declarações como dados. A execução geral de JavaScript/TypeScript/Python, cotas configuráveis e seus testes de confinamento dependem de um executor aprovado em Linux e Windows.
- Rust e WebKitGTK 4.1 de desenvolvimento não estavam disponíveis. A primeira entrega usa um servidor Python local e uma integração de janela pywebview opcional. Tauri, Manim e Remotion aguardam integração. Blender foi detectado, porém o adaptador 3D é pendente.
- O lançador gerenciado de prévia precisa gravar em um diretório de estado somente leitura no ambiente. A prévia foi iniciada como processo local e exige reinício manual se o ambiente suspender.

## Verificação desta entrega

- Build TypeScript/Vite passou no Linux com Node 24 e Pillow 12.2.0 no ambiente Python 3.12.
- Os 12 testes automatizados passaram com FFmpeg, FFprobe, Flite e Piper disponíveis. A suíte exercitou MP4, WebM, GIF, sequência PNG, WAV, Sary, SRT, mídia importada, revisão, backup e cancelamento.
- Chromium verificou prévia, reprodução, navegação, fila e download SRT, além do diagnóstico de código. O endpoint de backup entregou um ZIP com o banco e a exportação.
- FFprobe confirmou MP4 H.264/AAC em 1280 × 720. SaryQuest tem 18 s, Trilhume tem 15 s e Sinal de Valor tem 12 s.
- O executável oficial do Ollama respondeu à consulta de versão. O servidor encerrou ao tentar criar o diretório de inicialização .ollama em uma área somente leitura do usuário Cloud. A geração por prompt permanece sem validação com um modelo real nesta instância.

## Teste adicional de renderização 3D

- Blender 4.3.2 criou, salvou e reabriu a cena procedural em demos/tartaruga-3d. Cycles em CPU renderizou 48 quadros. FFprobe confirmou MP4 H.264, 640 × 360, 12 fps e duração de 4 s.
- O motor do SaryEditor importou o MP4 da tartaruga e reexportou um corte de 2 s. A cena editável, o script e o vídeo estão incluídos na distribuição de fonte. A interface de edição 3D continua pendente.
- O build e os 12 testes do estúdio passaram novamente.

## Biblioteca de recursos 3D

- Implementadas busca, prévias, escolha de variantes, fila em lote, biblioteca offline e exportação ZIP com origem e licença.
- Validada no Chromium a sequência de busca até exportação, usando respostas simuladas dos provedores. O teste existente de reprodução e exportação SRT também passou.
- Validados deduplicação, persistência após reinício, registro no projeto, conteúdo do ZIP e validação de escolhas com respostas simuladas do Ollama.
- O Blender 4.3.2 renderizou e importou um PNG de 640 × 480 usando o modelo local de tartaruga. O build instalado desabilita a redução de ruído por falta de Open Image Denoise.
- Downloads reais do Poly Haven e do ambientCG aguardam acesso aos endpoints. O proxy respondeu HTTP 403. A execução com um modelo real do Ollama também está pendente.
- A suíte anterior depende do modelo de voz Piper para dois testes. O teste de importação/corte falha sem a voz, e o cenário de narração portuguesa é pulado.

## Geração de roteiro pelo Ollama

- A solicitação usa um esquema JSON com título e lista de cenas obrigatórios. Uma resposta fora do formato gera uma segunda tentativa com instruções mais curtas.
- Três testes do adaptador passaram. No Chromium, o prompt da aranha criou e salvou um projeto depois de uma primeira resposta sem cenas. As respostas do Ollama foram simuladas.

## Narração na prévia

- A aba Voz reproduz no navegador o WAV sintetizado pelo mesmo motor da exportação. Projetos novos gerados pelo Ollama pedem texto de narração e idioma por cena. Projetos existentes podem copiar a legenda para a narração.
- O Chromium reproduziu e pausou a fala em inglês (Flite) e em português brasileiro (eSpeak NG) e baixou um MP4 com faixa AAC e sinal de áudio em cada idioma.
- Na suíte Python, 18 testes passaram, incluindo importação, corte e exportação de vídeo. O teste específico do modelo Piper Faber foi pulado porque o proxy bloqueou o acesso ao modelo.

## Geração de vídeo 3D e modelos baixados

- O prompt da aranha na árvore com passarinho gerou um clipe no Blender. No Chromium, o projeto abriu com o vídeo na linha do tempo e reproduziu. O arquivo baixado tem 640 × 360, 60 quadros diferentes, 5 segundos e áudio AAC.
- Os 176 modelos locais Quaternius vêm de Ultimate Nature, Ultimate Stylized Nature, Ultimate Animated Animals, Animated Dinosaurs e Animated Fish. Os arquivos têm origem e licença no catálogo offline.
- As APIs Poly Haven e ambientCG e os links diretos de download Quaternius continuaram com HTTP 403 no proxy do ambiente. A seleção de modelos Quaternius foi obtida por cópias documentadas dos pacotes CC0.

## Geração como tela inicial

- A tela Geração aceita o prompt, acompanha a fila e reproduz o MP4 pronto. O acervo e a linha do tempo abriram em abas separadas.
- No Chromium, a geração de recife passou do prompt ao MP4 com 48 quadros distintos. O plano recebido de um Ollama simulado reutilizou o peixe-palhaço do acervo e construiu um submarino, que apareceu como GLB no acervo.
- Um cenário urbano sem Ollama renderizou com três GLBs e texturas locais. O acervo ganhou 11 peças Kenney CC0 verificadas.
- O build passou. A suíte rodou 27 testes, com 26 aprovados e o teste do Piper Faber pulado. Os testes Chromium de edição, legendas e narração também passaram.
