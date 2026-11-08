# SDD ledger — plan: docs/superpowers/plans/2026-11-08-fase-1a.md
Pre-flight: Task 2->5,6 (Concreto/Aco), 3->7,8 (Viga), 4->5,6 (Check) consistent.
Task 1: complete (pytest 2/2)
Task 2: complete (pytest 10 passed)
Task 3: complete (pytest 18 passed)
Task 4: complete (pytest 21 passed)
Task 5: complete (pytest 29 passed, 1 xpassed; exemplo do spec bate 7,95 cm²)
Task 6: complete (pytest 33 passed, 1 xpassed)
Task 7: complete (pytest 38 passed, 1 xpassed)
Task 8: Ruling: nova camada estrutcalc/core/calculo.py (projeto_padrao, calcular_projeto) — a UI não pode calcular e o plano não previa o orquestrador — custo se errado: mover uma função
Task 8: Ruling: ícones desenhados no próprio projeto (SVG simples) em vez de Lucide — sem rede para baixar e evita dúvida de licença (Lucide é ISC, não MIT) — custo: trocar por conjunto de ícones depois
Task 8: Ruling: fase 1a ignora viga.distribuidas/pontuais do arquivo; carga vem de g e q (kN/m) em todo o comprimento; fissuração (ELS-W) adiada, flecha elástica informativa — custo: itens da seção 11 do spec ficam para fase 1b
Task 8: complete (pytest 9 UI tests passed; capturas em docs/; texto das capturas aparece como quadrados só porque o modo offscreen não tem fontes)
Task 9: Ruling: gerar_memoria(projeto, calculo: ResultadoCalculo, caminho_pdf) — ResultadoCalculo já contém os checks; assinatura do plano tinha parâmetros redundantes — custo: nenhum
Task 9: complete (pytest 53 passed, 1 xpassed)
Task 10: complete (build ok, dist/EstrutCALC/EstrutCALC.exe abre e mostra a janela; pytest 55 passed, 1 xpassed)
Final review: self-review (no subagent dispatched: user pediu tudo em uma sessão e o ambiente restringe subagentes sem pedido) — Review Focus coberto por testes: sem carga, balanço, engaste, seção insuficiente, fck>50, entradas inválidas, arquivo corrompido, UI offscreen
Final: minor (deferred): ELS-W (fissuração) e flecha com inércia fissurada não implementados; fase 1b (desenho com mouse) pendente
Final: minor (deferred): fórmulas e coeficientes da NBR 6118:2023/8681 (fct, Ecs, ρmin, ψ2, cisalhamento) escritos de memória; o autor deve conferir
Fase 1b: complete (pytest 85 passed, 1 xpassed; build ok; captura docs/captura-1b.png)
Fase 1b: Ruling: arrastar apoios/cargas para mover não implementado (só criar/apagar) — estava fora do escopo do plano 1b — custo: refazer para mover
Fase 1b: Ruling: ELS-W e flecha com inércia fissurada continuam fora — dependem de fórmulas da norma que não pude conferir — custo: fase própria
Fase 2 (lajes): complete (pytest 117 passed, 1 xpassed; build ok; captura docs/captura-laje.png)
Fase 2: Ruling: placa por diferenças finitas em vez de tabelas de coeficientes (Marcus/Czerny/Bares) — não consigo reproduzir tabelas de memória e o método numérico é verificável contra Navier e Timoshenko — custo: resultados diferem alguns % de programas que usam tabelas
Fase 2: Ruling: teste da laje esbelta corrigido (My máximo ocorre perto das bordas curtas, confirmado por Navier) — expectativa original estava errada, não o solver
Fase 2: Ruling: grade limitada a ~2500 incógnitas (solver denso) — evita memória de centenas de MB em lajes muito esbeltas — custo: precisão ~1-2% nelas
Final: minor (deferred): cisalhamento da laje (VRd1) e fissuração/flecha fissurada não verificados; bordas livres e lajes não retangulares fora do escopo; coeficientes de lajes (h mín 8 cm, As,min 0,67 ρmin, cobrimentos, espaçamentos) escritos de memória — o autor confere
Fase 3 (pilares): complete (pytest 162 passed, 1 xpassed; build ok; captura docs/captura-pilar.png)
Fase 3: Ruling: pilares só até fck 50 MPa (parábola-retângulo com εc2 2‰, εcu 3,5‰, n 2) — acima disso o diagrama da NBR 6118:2023 não pôde ser conferido — custo: C55+ recusado com mensagem
Fase 3: Ruling: flexão oblíqua pela interação linear (α = 1, conservadora) sobre MRd de cada direção — evita citar de memória o expoente da norma — custo: um pouco mais de armadura que o necessário
Fase 3: Ruling: curva N-M vetorizada (7x mais rápida) depois de medir 1,6 s por dimensionamento — testes de capacidade (N0 analítico e bloco retangular) continuaram passando
Final: minor (deferred): pilares só biapoiados de seção constante com λ ≤ 90; sem efeitos globais, fluência, cisalhamento nem pilar-parede; esbeltez/αb/λ1/momento mínimo/curvatura/As,min/estribos/cobrimentos escritos de memória — o autor confere
Fase 4 (pórtico plano): complete (pytest 191 passed, 1 xpassed; build ok; captura docs/captura-portico.png)
Fase 4: Ruling: interface gera pórtico regular (vãos × pavimentos); o solver aceita geometria qualquer pela API, mas edição de nós/barras (tabelas ou mouse) ficou fora — a fase pedia análise e dimensionamento integrados — custo: fase própria para editor livre
Fase 4: Ruling: rigidez bruta (Ecs·I) e estrutura tratada como indeslocável; γz e redução de rigidez não calculados — avisado no relatório — custo: efeitos globais ausentes em edifícios altos
Fase 4: Ruling: pilares dimensionados nas 3 combinações candidatas (maior N, maior M, maior excentricidade) e calcular_pilar passou a usar busca binária — evita ~80 dimensionamentos por pórtico — custo: a menor armadura pode não ser exatamente a mínima, mas passa
Fase 4: Ruling: ψ0 q=0,5 e vento=0,6, γ=1,4 e limite H/1700 de memória — o autor confere
Final: minor (deferred): cargas de vento só como forças nodais no pilar da esquerda; sem cargas pontuais nas vigas pela interface; deslocamento lateral informativo usa vento característico; relatório de pórtico sem detalhamento de armadura longitudinal por barra
Fase 5 (aço NBR 8800): complete (pytest 238 passed, 1 xpassed; build ok; captura docs/captura-aco.png)
Fase 5: Ruling: fórmulas da NBR 8800 na formulação de 2008, centralizadas em PARAMETROS; o texto da edição 2024 não foi acessado e a pesquisa não achou os limites novos (só que mudaram limites de esbeltez/classificação) — o autor deve conferir e ajustar — custo: resultados podem diferir do texto 2024, principalmente na classificação de seções
Fase 5: Ruling: perfil I definido por d, bf, tf, tw (sem catálogo de perfis laminados) — não consigo reproduzir tabelas de memória; raios de concordância ignorados — custo: propriedades de laminados ligeiramente conservadoras
Fase 5: Ruling: campo do Projeto chamado barra_aco (e não aco) porque já existe Projeto.aco (aço da armadura) — colisão pega pelos testes antes de ir ao ar
Fase 5: Ruling: teste de continuidade FLT em Lr com tolerância 1% — a norma usa a constante aproximada 0,039 em Mcr, então Mcr(λr) ≈ Mr (0,2%)
Fase 5: Ruling: tabela F.1 aplicada ao I laminado/soldado; alma comprimida com Q usa σ = fy (conservador) — custo: Qa levemente menor
Final: minor (deferred): sem catálogo de perfis (W/HP/VS), sem barras de seção composta, sem ligações, sem alma esbelta (anexo H), sem flexão em perfis U/L/tubos, sem estabilidade global; flexão oblíqua e Cb manual (assistente só para viga biapoiada com carga uniforme)
Fase 6 (madeira NBR 7190): complete (pytest 274 passed, 1 xpassed; build ok; captura docs/captura-madeira.png)
Fase 6: Ruling (decisão do autor, 'misto etiquetado'): confirmado da 7190-1:2022 = kmod,1·kmod,2 (0,70 longa duração/umidade 1), kM 0,7, γg 1,4/1,0, γq 1,5, ψ2 0,3, fmd = fc0d; o resto (γw, demais kmod, classes, estabilidade λ ≤ 80, cisalhamento, flecha L/200) da 7190:1997 (cancelada) — cada Check cita a edição de origem; PARAMETROS editáveis — custo: resultados podem divergir da 2022, que mudou as equações de estabilidade
Fase 6: Ruling: peças com λ > 80 reprovam com mensagem (equações da 2022 não obtidas) em vez de usar o método da 1997 para esbeltas
Fase 6: Ruling: ft0k padrão = fc0k (conservador); classes só dicotiledôneas C20/C30/C40/C60 de 1997 — o autor confere e digita as da 2022
Fase 6: Ruling: criado core/desenho_utilizacao.py para o gráfico de aproveitamento; o módulo de aço ainda tem cópia inline (refatorar depois)
Final: minor (deferred): sem coníferas, madeira laminada colada/MLC com kmod próprio, compressão normal/inclinada, ligações, vigas com instabilidade lateral (flambagem lateral), seção composta, fluência na flecha
Final: minor (deferred): pip install cryptography feito no ambiente de desenvolvimento só para ler um PDF de pesquisa criptografado (não é dependência do aplicativo)
Fase 7 (alvenaria NBR 16868): complete (pytest 310 passed, 1 xpassed; build ok; captura docs/captura-alvenaria.png)
Fase 7: Ruling: edição NBR 16868-1:2020 é a vigente; texto não acessado — confirmado por TCC aberto (UFCG, 2023) que a aplica: fk=0,70fpk (0,85 fppk; 0,60 tijolo), fator 0,80 argamassamento parcial, γm=2,0, estádio III (εa 0,30 %, εs 1 %, bloco 0,8x com fd), bf ≤ 6t, tabela fbk→fpk de blocos de concreto; de memória (etiquetado): R=1−(λ/40)^3, λ ≤ 24, hef, cisalhamento fvk0+0,5σ — o autor confere
Fase 7: Ruling: fvk0 e limite de fvk são digitados pelo usuário (valores padrão de exemplo) em vez de tabela de memória
Fase 7: Ruling: parede não armada por tensões (sem tração e σmax ≤ fd); armada por estádio III com armadura concentrada em d
Final: minor (deferred): grauteamento, abas (flanges), paredes com aberturas, verificação de flexão fora do plano, paredes de alvenaria armada com armadura distribuída, taxas mínimas/máximas de armadura, tração na flexão (ftk), compressão localizada/apoio
Final: minor (deferred): refatorar o gráfico de aproveitamento do aço para usar core/desenho_utilizacao.py
Fase 8 (3D, IFC e DXF): complete (pytest 339 passed, 1 xpassed; build ok com autoteste do pacote; captura docs/captura-3d.png)
Fase 8: Ruling: visualização 3D com matplotlib (mplot3d) em vez de PyVista/VTK previsto no spec — evita ~150 MB e dependência de OpenGL; custo: menos interativa e sem iluminação/seleção de elementos
Fase 8: Ruling: bug real achado por teste independente: IFC saía em milímetros (assign_unit padrão) enquanto as coordenadas eram metros; o teste de ida e volta não via (as duas pontas erravam igual) — corrigido com unidade METROS e testes com o motor ifcopenshell.geom e calculate_unit_scale
Fase 8: Ruling: IFC importa só sólidos extrudados de IfcRectangleProfileDef e IfcIShapeProfileDef (demais viram aviso); DXF importa eixos (LINE/LWPOLYLINE) como elementos lineares com seção padrão — custo: não lê malhas IFC/DXF arbitrárias
Fase 8: Ruling: a cena 3D não é gravada no .ecalc (é derivada dos módulos ou importada) — custo: reimportar ao reabrir
Fase 8: Ruling: executável passou de ~180 MB para 340 MB (ifcopenshell) — build.ps1 agora roda o --autoteste do pacote (cálculo + IFC + DXF) e falha se der erro
Final: minor (deferred): SKP (via IngeTrazo), DWG, perfil I extrudado só em eixo reto, aberturas/armaduras no IFC, propriedades (psets) e materiais IFC, importar IFC/DXF como modelo de análise, seleção/ocultação de elementos na vista 3D
Fase 9 (IngeTrazo): complete (pytest 359 passed, 1 xpassed; build ok com autoteste; validado no IngeTrazo real e desfeito)
Fase 9: Ruling: protocolo da ponte lido do código aberto do IngeTrazo (plugins/ai_bridge.py): TCP 127.0.0.1:4763, JSON por linha {id, tool, args} -> {id, ok, result|error}; ferramentas run_python, query_model, screenshot, undo, redo; sem autenticação; UM cliente por vez
Fase 9: Ruling: o EstrutCALC abre uma conexão por chamada (não segura a vaga). Confirmado em teste real: com o adaptador MCP do assistente conectado, uma segunda conexão fica sem resposta — o cliente avisa 'um cliente por vez'
Fase 9: Ruling: validado no IngeTrazo real pela ponte desta sessão: envio de pórtico + perfil I (4 grupos, limites do modelo conferiram), leitura do modelo (vértices via v.position) e desfazer; estado final do documento igual ao inicial (1 grupo 'Engenheiro')
Fase 9: Ruling: código enviado é só ASCII (ascii() nos literais) e o prefixo dos grupos é 'EstrutCALC - ': a passagem pelo meu adaptador estragou o '·' nos nomes; evita depender de codificação
Fase 9: Ruling: faces enviadas com orientação anti-horária vista de fora (exigência do IngeTrazo): a malha da cena tinha as tampas invertidas; corrigido em faces_orientadas e testado por volume com sinal (teorema da divergência)
Fase 9: Ruling: 'Ler modelo' devolve caixas envolventes verticais (o IngeTrazo não informa seção/eixo dos membros)
Final: minor (deferred): SKP/DAE (o IngeTrazo abre; o EstrutCALC não gera), enviar armaduras/cargas/diagramas ao IngeTrazo, sincronização contínua, instâncias de componente com xform no 'Ler modelo', teste automático contra o IngeTrazo real (só manual, pois exige o app aberto)
Revisão geral: complete (pytest 363 passed, 1 xpassed; cobertura 95 %; ruff F/E9 limpo; build ok com autoteste)
Revisão: achados corrigidos — imports não usados (calculo_pilar, calculo_portico, painel_3d), variável de laço não usada (calculo_portico), gráfico de aproveitamento do aço duplicado em 2 lugares (agora desenho_utilizacao.py), ramos de perfil laminado e proteções do aço sem teste (4 testes novos com valores à mão)
Revisão: achados NÃO corrigidos (decisão do autor ou fase própria) — ver docs/CONFERENCIA-NORMAS.md; lacunas do spec original: fissuração ELS-W, flecha fissurada, SKP/DWG, edição livre de nós/barras do pórtico, PyVista/VTK (usado matplotlib), γz/efeitos globais, catálogo de perfis, madeira/alvenaria parciais; janela.py tem ~860 linhas (candidata a divisão por aba), cálculos pesados rodam na thread da interface (≈1 s no pórtico, ~2 s no pilar oblíquo)
Revisão: exemplo 7,95 cm² (viga 30x65) segue xfail/xpass aguardando confirmação do autor
Descida de cargas pelo IngeTrazo: complete (pytest +30 testes novos; validado no IngeTrazo real: grupos criados com box(), camada lida como string, classificação correta; documento restaurado)
Descida: Ruling: classificação por camada (precedência) e nome do grupo com palavras-chave sem acento/caixa; geometria pela caixa envolvente alinhada aos eixos (membros inclinados/rotacionados em planta não são tratados)
Descida: Ruling: lajes repartidas a 45° (triângulos nas bordas menores, trapézios nas maiores), cargas por trecho na viga; vigas pelo solver 1D com apoios nos pilares e em vigas principais (secundárias); pilares em cadeia vertical (salto máx 1 m); paredes sobre viga viram carga linear, sobre laje espalham na área; γ alvenaria 14 kN/m³ e γ concreto 25 kN/m³ editáveis — conferir
Descida: Ruling: equilíbrio verificado por teste (Σ bases = Σ aplicado) e diferenças viram avisos; viga de transição, laje em balanço, lajes não retangulares e escadas ficam fora
Descida: Ruling: o painel esquerdo da aba 3D ganhou barra de rolagem (os controles passaram a ocupar toda a altura e escondiam a vista 3D)
Descida: minor (deferred): PDF da descida de cargas; enviar cargas ao pórtico; momentos nos pilares (excentricidades de vigas) não calculados; tolerância única; combinações ELU não aplicadas (valores característicos)
