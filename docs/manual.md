# EstrutCALC 0.3.0 — manual do usuário

O EstrutCALC lança e calcula estruturas de concreto simples sobre uma planta de arquitetura, e traz calculadoras avulsas de concreto, aço,
madeira, alvenaria e fundações. **É uma ferramenta de apoio: o engenheiro responsável confere e assina (ART/RRT).** Várias fórmulas foram
escritas sem consulta ao texto oficial das normas; o arquivo `CONFERENCIA-NORMAS.md`, na pasta do programa, diz item por item o que conferir.

## 1. Instalar e abrir
Execute `EstrutCALC-0.3.0-instalador.exe`. Ele instala só para o seu usuário, sem senha de administrador, e substitui a versão anterior sem tocar nos seus
projetos. O instalador não tem assinatura digital: se o Windows avisar, use *Mais informações → Executar assim mesmo*. Este manual fica no
menu Iniciar, em *Manual do EstrutCALC*.

O programa abre em branco, com a janela do **Guia passo a passo** ao lado.

## 2. Guia passo a passo
![Janela do guia](captura-guia.png)

O guia conduz o projeto do arquivo novo à lista de materiais, em 13 passos. Ele flutua sobre o programa e pode ser arrastado.

- **✓** passo feito; **▶** próximo passo a fazer. O programa olha o seu projeto para saber o que já está pronto e avança sozinho.
- O **botão largo** executa o passo aberto: abre o arquivo, liga a ferramenta ou faz o cálculo.
- **Anterior** e **Próximo**, ou um clique na lista, mostram qualquer passo. Nada fica bloqueado.
- Em *Conferir a escala*, *Definir os pavimentos* e *Conferir materiais e solo*, marque **Já conferi este passo** quando terminar.
- Se você mudar a estrutura depois do cálculo, os passos de cálculo, memória e lista voltam a ficar pendentes.

Feche a janela quando quiser; **F1** ou *Ajuda → Guia passo a passo* a traz de volta. O programa lembra se ela estava aberta. As marcas feitas à mão e
as dos PDFs gerados valem só enquanto o projeto está aberto.

## 3. Lançar uma estrutura, do início ao resultado
### 3.1 Salvar o projeto
*Arquivo → Salvar* (Ctrl+S) grava um arquivo `.ecalc`. Salve no começo e durante o trabalho: não há gravação automática. Projetos da versão 0.1 abrem
normalmente. Projetos salvos na 0.3 podem não abrir nas versões anteriores.

### 3.2 Importar a planta
![Planta importada](captura-base.png)

Clique em **Importar base de arquitetura (DWG ou DXF)** e confirme a unidade: o diálogo mostra o tamanho que a planta terá. DWG exige um conversor
instalado (ODA File Converter ou CADCraft), que não acompanha o programa; sem ele, salve a planta em DXF. Na aba **Base** você pode:

- **Calibrar escala por dois pontos**: clique em dois pontos e digite a distância real. Faça isto antes de lançar os eixos, porque o que já foi lançado não se move.
- **Alinhar por dois pontos**: gira a planta até a linha clicada ficar horizontal ou vertical.
- Ligar e desligar **camadas** e mudar a **intensidade** da planta. Desligue mobiliário e hachuras: ajuda o programa a achar as paredes.

Sem planta, escolha **Lançar a estrutura do zero** e siga para a grade de eixos.

### 3.3 Eixos pelo centro das paredes
Na aba **Lançar**, clique em **Eixo pelo centro das paredes (2 cliques)**. Clique dentro de uma parede e depois num segundo ponto. Não é preciso mirar o meio:
o programa acha as duas faces e usa o centro. O quadrado verde mostra o centro encontrado, e a linha tracejada mostra o eixo antes do segundo clique.

![Eixos lançados pelo centro das paredes](captura-eixos.png)

| Ortogonal (F8) | Resultado |
|---|---|
| **Ligado** | Eixo vertical ou horizontal. O segundo clique dá a direção e pode cair em qualquer lugar; o eixo passa pelo centro da primeira parede que tem essa direção (ou da segunda, se só ela tiver). |
| **Desligado** | O eixo liga os centros das duas paredes clicadas, em qualquer ângulo. Para seguir uma parede inclinada, clique duas vezes nela, em pontos afastados. |

- Num canto ou encontro de paredes, vale o cruzamento dos dois centros.
- São reconhecidas paredes de **5 a 40 cm** desenhadas com duas linhas paralelas. A espessura encontrada aparece no rodapé: confira.
- Se aparecer *Não encontrei uma parede*, aproxime o zoom, clique onde as duas faces existem (fora de portas e janelas) e veja se a camada das paredes está ligada.
- Os nomes seguem a **Sequência** escolhida, na ordem dos cliques. Duplo clique na lista **Eixos lançados** renomeia; **Apagar eixos marcados na lista** remove.
- Ctrl+Z desfaz. Esc ou o botão direito encerra o comando.

**Grade por medidas.** Digite os vãos em metros, separados por `;`, e clique em **Criar / substituir eixos**. Atenção: este botão troca **todos** os eixos,
inclusive os lançados pelas paredes. A grade parte sempre do ponto (0; 0).

### 3.4 Pilares, vigas e lajes
- **Pilar**: informe bx × by e o **Giro do pilar** (graus, sentido anti-horário) e clique nos cruzamentos dos eixos. O contorno laranja mostra como ele vai
  ficar. Sobre um eixo inclinado, o cursor também se prende ao longo dele.
- **Viga**: clique nos pilares em sequência; o botão direito encerra. Marque **com alvenaria em cima** quando houver parede sobre ela.
- **Laje**: clique em dois cantos opostos. Ela precisa de viga nas quatro bordas.

**Terminar um comando:** o botão direito ou **Esc** encerra a ferramenta e devolve a **seta de edição**. Com a seta, um clique seleciona e o **duplo clique abre os
dados** do pilar, da viga ou da laje. Enquanto você não encerra, dá para lançar vários elementos seguidos.

**Girar pilares:** selecione-os, informe o giro e clique em **Aplicar seções à seleção**, ou use **Girar pilares selecionados 90°**. O giro aparece na planta, nas
vistas e no DXF, e a sapata isolada gira junto. O dimensionamento do pilar é feito nos eixos dele e não muda com o ângulo. Numa sapata associada ou de divisa e no
radier, o pilar girado entra como um quadrado do menor lado, com aviso: confira a geometria.

Para mudar várias seções, use **Selecionar** (Shift soma à seleção) e **Aplicar seções à seleção**. **Apagar** ou a tecla Delete remove. Roda do mouse: zoom; botão
do meio: arrastar; duplo clique do meio: ver tudo; F3: captura de pontos; F8: ortogonal.

**Limite importante:** o cálculo só aceita vigas paralelas a x ou y. O eixo inclinado serve para locar pilares; uma viga sobre ele é recusada.

### 3.5 Pavimentos e dados gerais
Na aba **Pavimentos**, **Copiar para um novo pavimento acima** repete o atual; depois ajuste nome, pé-direito, g adicional e q de cada um. Na aba **Geral**, confira
fck, classe de agressividade, peso da alvenaria e tensão admissível do solo, ou marque **Fundação em estacas** e informe a carga da estaca. Os valores
iniciais são exemplos: use os do projeto e da sondagem.

### 3.6 Verificar e calcular
![Estrutura calculada](captura-lancamento.png)

**Verificar modelo** lista os problemas; clique num deles para ir ao elemento. Os marcados com ✖ impedem o cálculo. **Calcular estrutura (F5)** faz a descida de
cargas até a base, dimensiona lajes, vigas e pilares e sugere as fundações. As cores mostram o aproveitamento: verde é folga, vermelho é limite ou
reprovação. O painel de resultados traz cada verificação com fórmula, valores e item da norma.

**Corrigir problemas** lista o que o programa sabe consertar e o que ele faria em cada caso. **Tudo vem desmarcado: só é aplicado o que você marcar**, e um Ctrl+Z
desfaz o conjunto.

![Correções com autorização](captura-correcoes.png)

| Problema | Correção proposta |
|---|---|
| Pilar que não desce | Criar o pilar nos pavimentos de baixo |
| Borda de laje sem viga, com pilares nos cantos | Criar a viga, com a seção mais usada no pavimento |
| Pilar a até 10 cm de um eixo | Alinhar ao eixo |
| Pilar com giro diferente do de baixo | Igualar ao de baixo |
| Lajes sobrepostas e os demais | Só avisa: a decisão é sua |

O programa não aumenta seções sozinho: se um elemento não atende, mude a seção e recalcule.

### 3.7 Vistas: 3D, elevações e corte
![Vista 3D](captura-vistas.png)

*Lançamento → Vistas* abre a aba com o **3D** (arraste para girar), as **quatro elevações** (frontal, posterior, esquerda e direita) e o **corte**. Para cortar,
clique em **Definir corte na planta** e em dois pontos; o que o corte atravessa aparece cheio, e o que fica atrás, claro. **Olhar para o outro lado do corte**
inverte o sentido. As vistas acompanham o lançamento. O disquete salva em PNG, PDF ou SVG.

### 3.8 Memória e lista de materiais
*Lançamento → Memória de cálculo da estrutura (PDF)* e *Relatório → Lista de materiais* (PDF ou Excel). A lista soma também o que estiver calculado
nas calculadoras avulsas.

### 3.9 Limites do lançamento
Vigas em x ou y, sempre entre dois pilares; lajes retangulares; todo pilar precisa continuar até o primeiro pavimento (sem viga de transição); pilares sem momento de ligação
com as vigas (vale o momento mínimo da norma); sem vento nem γz. Paredes curvas não geram eixo.

# Calculadoras avulsas
Abrem pelo menu **Cálculos avulsos**, cada uma na sua aba, e não dependem do lançamento. F5 calcula a aba aberta.

## Viga contínua
1. Abra *Cálculos avulsos → Planta* (e *Diagramas*). No painel **Propriedades**, à direita, informe vãos (separados por `;`, em metros), balanço, apoio
   inicial, seção b × h (cm), classe de agressividade, fck (MPa) e cargas g e q (kN/m).
2. Pressione **F5**. A aba **Diagramas** mostra M, V e flecha; o painel inferior lista cada verificação com fórmula, valores e item da norma (NBR 6118:2023).
3. **Relatório → Gerar memória de cálculo (PDF)** cria a memória.

Limites: seção retangular com armadura simples.

## Fundações: sapata isolada e prancha
Aba **Fundações**: informe Nk, momentos, horizontais, pilar, tensão admissível do solo, profundidade e materiais. Deixe A, B e h em 0
para dimensionamento automático (múltiplos de 5 cm, com o peso da sapata e do solo) ou fixe qualquer um. O cálculo classifica a sapata
em rígida (armadura pelo método das bielas) ou flexível (flexão e punção), detalha as barras N1/N2 (10 a 20 cm de espaçamento, ganchos)
e verifica solo, tombamento e deslizamento. Menu **Relatório**: memória de cálculo (PDF), **Prancha da sapata (DXF)** e **(PDF)**:
folha A3 com planta, cortes A-A e B-B, quadro de ferros e carimbo; o DXF está em mm de papel, na escala indicada no carimbo.
Os valores de norma são de memória e vêm etiquetados: confira em `CONFERENCIA-NORMAS.md`.

## Desenho e edição estilo CAD
**Aba Desenho 2D:** prancha livre. Botões e linha de comando (L, PL, REC, C, A, T, DIM; M, CO, RO, ESC, MI, O, TR, EX, AR, X, J, F, E, U) com os mesmos prompts do AutoCAD: clique ou digite
pontos como `x,y`, `@dx,dy`, `@distância<ângulo` ou só a distância na direção do cursor; Enter ou botão direito conclui e repete o último comando; Esc cancela. **Seleção:** clique (de novo desmarca) ou janela;
arrastar da esquerda para a direita seleciona o que está dentro, da direita para a esquerda também o que cruza; pode-se selecionar antes do comando. **Captura de pontos** (F3): extremidade, ponto médio, centro,
quadrante, interseção, perpendicular, mais próximo e grade; **ortogonal** (F8); roda do mouse dá zoom e o botão do meio faz pan. **Camadas** com cor, visibilidade e trava (objetos em camada travada não são editados).
Arquivos: abrir e salvar **DXF** (linhas, polilinhas, círculos, arcos, textos; blocos são expandidos; cotas saem como linhas e texto) e exportar PNG/PDF/SVG; o desenho é gravado no `.ecalc`.
**Planta do edifício:** a aba Planta ganhou os comandos MOVER, COPIAR, GIRAR 90°, ESPELHAR, MATRIZ, ESTICAR e APAGAR (botões ou linha de comando, janela de seleção, captura nos centros e cantos dos pilares, pontos médios das vigas e
cantos das lajes, ortogonal, desfazer/refazer que inclui também os cliques das ferramentas, o gerador e as tabelas). Mover uma viga move seus dois pilares; copiar reaproveita pilares que caem sobre pilares existentes (copie uma baia
inteira ao lado e ela se liga à anterior); esticar move só os pilares da janela, as vigas ligadas acompanham e as lajes cujos cantos coincidem com eles também; toda edição que deixe uma viga fora de x ou y é recusada e desfeita.
**Ponte:** menu Edifício → enviar a planta ao Desenho 2D (camadas PILARES, VIGAS, LAJES, TEXTOS), converter o Desenho 2D em pavimento (retângulos na camada PILARES, linhas nas VIGAS, retângulos nas LAJES) e exportar a planta em DXF.
Limites: aparar e estender só em linhas; canto só com raio 0; sem hachura, blocos, estilos de linha e cotas associativas; no pavimento só rotações de 90°.

## Edifício (pavimento tipo): perspectiva isométrica, soma de cargas e fundações
Aba **Edifício**. Monte o pavimento tipo de duas formas, que se misturam: (1) **Gerar grade** com os vãos em x e em y (listas separadas por ';'), as seções padrão e,
se quiser, alvenaria nas vigas do perímetro; (2) **desenhar na planta**: ferramentas Pilar (clique; encaixa em 5 cm ou no alinhamento de outro pilar), Viga (clique
em dois pilares alinhados com x ou y), Laje (dois cantos opostos), Apagar e Selecionar. As abas Pilares/Vigas/Lajes são tabelas editáveis (inclusive a **divisa** do
pilar: x0, x1, y0 ou y1, o lado do lote em que ele está encostado). **Calcular edifício** faz a descida de cargas de cada pavimento, soma de cima para baixo até a base de cada pilar
(com cobertura de cargas próprias, opcional), dimensiona cada viga, pilar e laje de cada pavimento com os módulos de Viga, Pilar e Laje (clique numa linha da aba Resultados para
ver as verificações) e sugere as fundações. A aba **Isométrica** mostra o conjunto (projeção ortogonal, 35,264°/45°) e pode colorir pelo aproveitamento (verde folgado, vermelho no limite ou reprovado);
o menu **Edifício** exporta a perspectiva em PNG, PDF ou SVG e gera a memória em PDF. **Regras das fundações:** estacas marcadas → bloco por pilar; senão sapata isolada por pilar;
pilar marcado na divisa com vizinho alinhado → sapata de divisa com viga de equilíbrio; sapatas que se encostam → associada (par alinhado); sapatas cobrindo mais de 50 % da área do pavimento,
ou encostadas em arranjo que a associada não resolve → radier (calculado se a malha é regular, só recomendado se não). Limites: pavimentos iguais entre si (só a cobertura difere), vigas e lajes ortogonais,
pilares sem momento de ligação com as vigas (vale o momento mínimo da norma), sem vento e sem γz do edifício; o cálculo de edifícios grandes leva alguns segundos por pavimento.

## Pórtico por pavimento e catálogo de perfis W
Na aba **Pórtico**, os campos "por pavimento" aceitam um valor para cada pavimento (do 1º ao último, separados por ';'): pé-direito, altura de vigas
e de pilares, g e q das vigas e vento. Em branco vale o valor uniforme. Os vãos continuam iguais em todos os pavimentos e as barras são geradas em malha
regular; a edição livre de nós e barras continua só pela API. Na aba **Aço** há um catálogo de perfis **W** (dimensões escritas de memória, conferir no
catálogo do fabricante) e o botão **Sugerir o perfil W mais leve que atende**, que testa o catálogo por massa crescente com todas as verificações da aba.

## Serviço (ELS-W, flecha fissurada) e γz
Viga, laje e reservatório trazem um grupo **Fissuração e flecha com seção fissurada**: tensão no aço no estádio II com g + 0,4·q, abertura de
fissuras wk (limite 0,4/0,3/0,3/0,2 mm por classe de agressividade; no reservatório o limite é informado) e flecha total = flecha elástica × Ic/Ieq
(Branson) × (1 + Δξ), contra L/250. O pórtico calcula o **γz** com rigidez reduzida (pilares 0,8 e vigas 0,4) e o vento de cálculo: γz ≤ 1,1 trata como
nós fixos; 1,1 < γz ≤ 1,3 majora os esforços do vento por 0,95·γz; acima de 1,3 reprova. Todas as fórmulas são de memória e precisam ser conferidas.

## Escada e reservatório
Abas **Escada** (lance reto com patamares opcionais, biapoiada, por metro de largura) e **Reservatório** (retangular, apoiado no solo, com tampa);
menu **Escada e reservatório** para memória e pranchas. A escada verifica Blondel, flexão, cisalhamento e flecha elástica informativa. O reservatório
dimensiona as paredes (balanço vertical + faixas horizontais com momento de canto e tração, em três zonas de pressão), o fundo (armadura mínima, laje no
solo) e a tampa (laje apoiada). A parede verifica a abertura de fissuras (ELS-W, wk informado, 0,2 mm por padrão) e, além disso, um limite prático de tensão no aço em serviço
(150 MPa, editável) que também governa a armadura; confira ambos para a classe de agressividade exigida. Limites: reservatório apoiado (não elevado nem enterrado),
sem empuxo de terra, sem cargas de vento ou sísmicas; escada de um lance biapoiado (sem lances em L/U nem escada em balanço).

## Fundações: corrida, bloco sobre estacas, associada, divisa e radier
Cada tipo tem a sua aba (a **Sapata isolada** tem a sua, descrita acima) e o menu **Fundações** gera a memória em PDF e a prancha A3 (DXF ou
PDF) de qualquer um; todos entram na **Lista de materiais**. Campos com "0 = automático" são dimensionados pelo programa (múltiplos de 5 cm).
**Bloco sobre estacas:** você informa a carga admissível de cada estaca (do projeto de fundações ou do fabricante), o diâmetro e o tipo; o
programa não calcula capacidade por SPT. **Radier:** o coeficiente de reação kv é dado seu (o padrão de 30 MN/m³ é só um exemplo). **Sapata de
divisa:** o programa dimensiona a sapata de divisa, a viga de equilíbrio e a sapata interna com o alívio informado. Limites: blocos de 1 a 6
estacas sem efeito de grupo, radier retangular com pilares em malha regular e cargas iguais, associada com dois pilares.

## Detalhamento, pranchas e lista de materiais
Depois de calcular uma viga, um pilar, uma laje, uma sapata ou um pórtico, o menu **Relatório** gera a prancha (A3, DXF ou PDF) e a
**Lista de materiais** (PDF ou Excel, à sua escolha). O programa escolhe as barras (menor massa que cobre a armadura calculada, até duas
camadas), numera as posições (N1, N2…) e monta o quadro de ferros; a lista soma aço por bitola (peso 0,00617·φ² kg/m, perda de 10 %
editável), concreto (m³) e fôrma (m²) de todos os elementos já calculados. No Excel os totais são fórmulas: ao editar um valor, a soma
recalcula. Limites desta versão: estribos de viga com espaçamento único (o do maior cortante), sem decalagem nem cortes de armadura
por diagrama, pilares sem grampos, lajes retangulares isoladas. Regras de ancoragem, ganchos e espaçamentos são de memória:
confira em `CONFERENCIA-NORMAS.md`.

## Edição de barras
![Janela de edição de barras](captura-barras.png)

**Editar barras…** está nos menus *Relatório* (todos os elementos), *Fundações*, *Escada e reservatório* e *Edifício* (que inclui o lançamento). Calcule antes; depois
escolha o elemento e mude posição, bitola, quantidade, comprimento e descrição. Dá para adicionar, duplicar e remover; **Voltar ao calculado** descarta a edição.

- As barras editadas valem na memória, no quadro de ferros das pranchas e na lista de materiais, e ficam gravadas no projeto.
- **Menos aço que o calculado é permitido, com aviso vermelho** (*ABAIXO DO CALCULADO*), que também sai na memória e na lista. Barra mais curta que a calculada também avisa.
  A comparação é por posição; uma duplicada (N1a) soma com a original (N1).
- As verificações do cálculo continuam sendo as da armadura **calculada**: o programa não refaz o cálculo com as barras editadas.
- O desenho da prancha também é o do cálculo; a prancha avisa que vale o quadro.
- Se o cálculo mudar depois da edição, as barras são mantidas com o aviso **REVISAR**. Confira e clique em **Já revisei: manter estas barras**, ou volte ao calculado.

## Módulos (abas)
Planta/Diagramas (viga), Laje, Pilar, Pórtico, Aço, Madeira, Alvenaria, Fundações e 3D. Cada aba tem o botão de cálculo
(F5 calcula a aba ativa) e gera a memória de cálculo em PDF pelo menu Relatório. Todos os módulos citam, em cada
verificação, o item e a edição da norma; verificações marcadas "de memória" ou "formulação 2008/1997" devem ser
conferidas contra o texto oficial (ver `CONFERENCIA-NORMAS.md`).

## 3D, IFC e DXF
Aba 3D: marque os módulos e clique em "Montar cena do projeto". Exporte IFC4 (sólidos extrudados) e DXF (elevação,
planta ou malha 3D); importe IFC (perfis retangular e I) e DXF (eixos de barras, na unidade e plano escolhidos).

## IngeTrazo
Abra o IngeTrazo e ligue a ponte (aba IA da bandeja lateral → Start bridge). Na aba 3D, "Enviar cena ao IngeTrazo"
cria um grupo por elemento (prefixo "EstrutCALC - ") em um único passo de desfazer (Ctrl+Z no IngeTrazo desfaz o
envio todo; reenviar substitui os grupos anteriores do EstrutCALC). "Ler modelo" traz os grupos do IngeTrazo como
caixas envolventes. A ponte atende **um cliente por vez**: se um assistente (MCP) estiver conectado, feche-o antes.

## Descida de cargas pelo modelo do IngeTrazo (ou IFC)
1. No IngeTrazo, nomeie os **grupos ou as camadas** com `pilar`/`coluna`, `viga`, `laje`/`piso` ou `parede`/`alvenaria`/`muro`
   (a camada tem precedência; acentos e maiúsculas não importam). Grupos sem essas palavras são ignorados com aviso.
2. Ligue a ponte, e na aba 3D clique em "Ler modelo do IngeTrazo". (Um IFC importado também serve.)
3. Ajuste γ do concreto e da alvenaria, g adicional e q das lajes e clique em "Calcular descida de cargas". O painel de
   resultados mostra lajes, vigas (apoios, g e q em kN e kN/m), pilares (Ng, Nq e Nk na base de cada trecho) e o equilíbrio
   entre o total aplicado e o total que chega à base; avisos listam bordas de laje sem viga, vigas com apoios insuficientes,
   paredes e pilares sem apoio.
4. Escolha uma viga ou um pilar e envie ao módulo correspondente (cargas características equivalentes, com peso próprio; no
   pilar, Nk = g + q e momentos zerados: informe os momentos de projeto).
Método aproximado: lajes repartidas a 45°, vigas por análise 1D com apoios nos pilares e em vigas principais, geometria pela
caixa envolvente (membros prismáticos alinhados a X/Y/Z). Valores característicos; conferir antes de usar em projeto.
