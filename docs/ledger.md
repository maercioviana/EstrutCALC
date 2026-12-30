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
Sapata isolada: complete (pytest suíte toda verde; prancha DXF/PDF conferida visualmente; spec docs/superpowers/specs/2026-11-08-sapata-isolada-design.md)
Sapata: Ruling: pré-dimensionamento itera com o peso REAL (sapata + solo) em vez dos 5 % do spec; o caso de referência saiu 1,95 × 1,95 × 0,55 m (e não 1,85) — custo: sapata um pouco maior; pp_pct só dá a área inicial
Sapata: Ruling: tensões com excentricidade nas DUAS direções fora do núcleo central (|ex|/A + |ey|/B > 1/6) levantam ValueError em vez de contato parcial biaxial — custo: o usuário precisa aumentar a sapata
Sapata: Ruling: com momento, bielas e flexão usam Nd equivalente = γf·σmax·A·B (conservador); horizontal no topo da sapata soma Hk·h ao momento, em módulo
Sapata: Ruling: d = h − cobrimento − 1 cm nas duas direções; N1 (paralela a A) fica embaixo e N2 sobre N1, sem reduzir d de N2; barras sempre com ganchos verticais (h − 2c), ancoragem com 0,7·lb
Sapata: Ruling: biela_compressao() recebeu (nd, ap, bp, d, fck_MPa, fcd) e armadura_flexao()/detalhar() ganharam h/ap/fck/fyd — assinaturas do plano estendidas; limites FS ≥ 1,5, σmax ≤ 1,3σadm e área comprimida ≥ 50 % são de memória
Sapata: Ruling: prancha só em A3 (layout fixo, mm de papel); DXF em mm de papel na escala do carimbo, escala escolhida entre 1:10 e 1:100 para a sapata caber em 110 mm
Sapata: Ruling: sem passos de commit (o autor não pediu) e sem ledger/worktree dos scripts do skill; testes escritos junto com o código, não vistos falhar um a um
Sapata: minor (deferred): leitura das reações da descida de cargas/pórtico; sapata corrida, associada, divisa e bloco sobre estacas; excentricidade biaxial com contato parcial; cortes sem hachura e prancha sem escolha de papel; ancoragem/ganchos detalhados no desenho; peso da sapata no solo não desconta o volume do pilar
Fase 1 (detalhamento, pranchas e materiais): complete (viga, pilar, laje, sapata e pórtico; lista em PDF e Excel; spec 2026-11-08-detalhamento-e-materiais-design.md)
Fase 1: Ruling: ElementoDetalhado ganhou o campo geometria (dados para a prancha) e detalhar_viga recebeu engastes (índices de apoios engastados) — assinaturas do plano estendidas
Fase 1: Ruling: estribos da viga com ESPAÇAMENTO ÚNICO pelo maior Vd (o spec dizia por trecho) — custo: mais estribos que o necessário nos trechos de menor cortante
Fase 1: Ruling: viga sem decalagem; negativas fixas em 0,25·vão e o mesmo conjunto de barras em todos os apoios (o maior Md negativo) — custo: aço a mais nos apoios menos solicitados
Fase 1: Ruling: armadura em 2 camadas gera aviso e mantém o d estimado para uma camada — custo: d real menor; conferir
Fase 1: Ruling: lajes: positivas retas entre cobrimentos, negativas só nas bordas engastadas; ResultadoLajeCalc.armaduras (φ, s) estruturado para evitar interpretar texto
Fase 1: Ruling: pórtico: vigas detalhadas como um vão com engastes nas duas pontas (negativa nas duas); resumo_vigas/resumo_pilares ganharam b, h, d, L, classe, fck e o ResultadoPilarCalc
Fase 1: Ruling: lista de materiais só inclui o que já foi calculado nas abas; elemento que falha vira linha com aviso, nunca some em silêncio
Fase 1: Ruling: build.ps1 continua abortando no PowerShell 5.1 (stderr do PyInstaller); rodar os mesmos comandos à mão
Fase 1: minor (deferred): estribos por trecho, decalagem e cortes de armadura, grampos de pilar, lajes contínuas/em balanço/escadas, hachuras e cortes mais ricos, folhas além de A3, orçamento com preços, leitura de reações para as fundações
Fase 2 (fundações): complete — sapata corrida, bloco sobre estacas (1 a 6), associada, divisa com viga de equilíbrio e radier; abas próprias, menu Fundações, memória, prancha DXF/PDF e lista de materiais
Fase 2: Ruling: cada tipo ganhou aba própria (painel_generico + campos) em vez de um seletor dentro da aba Fundações; a aba da isolada virou 'Sapata isolada'
Fase 2: Ruling: limites de compressão das bielas do bloco (1,4·αv2·fcd no pilar, 0,85·αv2·fcd na estaca) são de memória e incertos; a altura automática do bloco sobe até as bielas passarem ou θ chegar a 55°
Fase 2: Ruling: tirantes do bloco: R·(x − ap/4)/d por linha; n = 3 usa H/√3 nos três lados; direções sem tirante recebem malha mínima; ancoragem a partir do eixo da estaca
Fase 2: Ruling: radier por faixas de Winkler (kv informado), faixa com largura igual ao vão transversal, mesma carga em todos os pilares, malha regular; resulta conservador (espessura automática alta no padrão: 105 cm para 9 pilares de 800 kN)
Fase 2: Ruling: sapata de divisa tratada como concêntrica sob R1 (a excentricidade é absorvida pela viga); viga de equilíbrio sobe de altura automaticamente até os estribos caberem (BITOLAS_ESTRIBO ganhou φ10)
Fase 2: Ruling: associada com reação uniforme e sapata centrada no centro de cargas (sem momentos nos pilares); corrida/associada/radier sem efeito de momentos de pilar além dos informados
Fase 2: minor (deferred): efeito de grupo e SPT para estacas, blocos com mais de 6 estacas, radier com cargas diferentes ou malha irregular, radier por elementos finitos, associada com 3+ pilares e viga de rigidez, sapata de divisa com viga em balanço duplo, prancha do bloco sem corte B-B
Fase 3 (escada e reservatório): complete — abas Escada e Reservatório, menu Escada e reservatório, memória, prancha DXF/PDF e lista de materiais
Fase 3: Ruling: reservatório só retangular apoiado no solo, com tampa; fissuração substituída por limite de tensão no aço em serviço (150 MPa, editável, de memória) porque o ELS-W não existe no programa — custo: pode subdimensionar ou superdimensionar em relação ao wk exigido
Fase 3: Ruling: paredes por faixas (balanço vertical + faixas horizontais em 3 zonas com canto p·L²/12 e tração p·Lp/2); sem placa 3D com bordas livres; a mesma armadura horizontal por zona vale para as quatro paredes (a mais exigente)
Fase 3: Ruling: escada de um lance biapoiado com patamares retos; nº de degraus arredondado de lx/piso; sem lances em L/U, balanço ou viga-patamar
Fase 3: minor (deferred): reservatório elevado/enterrado/cilíndrico, empuxo de terra e subpressão, escada helicoidal ou em balanço, ELS-W e flecha fissurada, vibração
Fase 4 (ELS-W, flecha fissurada e γz): complete — viga, laje e reservatório com fissuração e flecha com seção fissurada; pórtico com γz
Fase 4: Ruling: ELS-W pela armadura positiva adotada (viga: menor massa em até 2 camadas, φ estimado com estribo de 5 mm); laje por direção; flecha fissurada com Ieq único no vão (Ic/Ieq × flecha elástica), conservador; ρ' desprezado
Fase 4: Ruling: γz calculado com rigidez reduzida 0,8/0,4 e cargas verticais 1,4·(g + 0,5·q); majoração automática do vento por 0,95·γz entre 1,1 e 1,3, reprovação acima; as demais verificações do pórtico usam a rigidez bruta
Fase 4: Ruling: reservatório mantém o limite de tensão no aço em serviço além do wk (informado, 0,2 mm); só a face interna vertical tem wk (as faixas horizontais com tração ficam só pelo limite de tensão)
Fase 4: minor (deferred): ELS-W do momento negativo e das vigas do pórtico, flecha da laje por Ieq variável, γz com cargas de vento nos dois sentidos e em pórticos irregulares, efeitos locais de 2ª ordem acoplados ao γz nos pilares do pórtico
Fase 5 (pórtico por pavimento e catálogo de perfis): complete
Fase 5: Ruling: 'edição livre de nós e barras' do pórtico entregue como variação POR PAVIMENTO (pé-direito, seções, cargas, vento) sobre a malha regular, não como editor gráfico de geometria arbitrária — custo: pórticos irregulares (vãos diferentes por pavimento, barras inclinadas, balanços) continuam só pela API do solver
Fase 5: Ruling: catálogo de perfis W escrito de memória (32 perfis); aviso na interface e na documentação; seleção pelo menor peso que atende a todas as verificações do módulo Aço, com os mesmos esforços e comprimentos
Fase 5: minor (deferred): perfis U, L, tubulares e soldados padronizados (CS/CVS/VS), vãos por pavimento, editor gráfico de nós e barras, pórtico espacial, interface para importar o catálogo do fabricante
Fase 6 (edifício): complete — modelo de pavimento, gerador de grade e desenho com mouse, descida de cargas por pavimento somada até a base, dimensionamento de todos os elementos, isométrica ortogonal e fundações sugeridas (spec 2026-11-08-edificio-design.md)
Fase 6: Ruling: cada pavimento é analisado sozinho (motor da descida de cargas) e as cargas são somadas de cima para baixo, em vez de uma análise do edifício inteiro — permite cargas diferentes na cobertura; pilar com topo a 5 cm abaixo do topo das vigas
Fase 6: Ruling: sem momentos de ligação viga-pilar (momento mínimo da norma) e sem vento/γz do edifício; vigas e lajes ortogonais; pavimentos iguais exceto a cobertura
Fase 6: Ruling: regras de escolha da fundação (50 % de cobertura → radier; folga de 5 cm; associada só para pares alinhados; divisa só com vizinho alinhado) são palpites de projeto; radier do edifício usa a maior carga em todos os pilares (conservador) e aumenta o balanço até o solo caber
Fase 6: Ruling: calcular_sapata automática passou a crescer 5 cm por vez até a ancoragem caber (antes reprovava sapatas pequenas)
Fase 6: Ruling: o cálculo roda na thread da interface (cursor de espera): edifícios grandes levam alguns segundos por pavimento
Fase 6: minor (deferred): pavimentos diferentes entre si, vigas inclinadas, lajes não retangulares, ligação viga-pilar com momento, vento e γz do edifício, cálculo em segundo plano com barra de progresso, estaqueamento em grupo, pranchas de planta de formas do pavimento
Fase 7 (ferramentas estilo CAD): complete — motor CAD (estrutcalc/cad), interpretador de comandos, aba Desenho 2D, ferramentas na planta do edifício, DXF e ponte desenho-pavimento
Fase 7: Ruling: motor CAD independente da interface (geom, modelo, comandos, dxf_io, ponte) com comandos escritos como geradores, para testar sem Qt; a tela (matplotlib no Qt) só encaminha cliques, janela, zoom e elástico
Fase 7: Ruling: cotas saem no DXF como linhas e texto (sem entidade DIMENSION) e voltam como linhas e texto; aparar/estender só em linhas; canto só com raio 0; sem hachura, blocos, tipos de linha, espessuras e cotas associativas
Fase 7: Ruling: no pavimento do edifício os comandos CAD são ortogonais por construção (rotação em múltiplos de 90°, espelho vertical ou horizontal, viga sempre entre pilares alinhados) e atômicos (se o resultado for inválido, volta ao estado anterior)
Fase 7: Ruling: mover/copiar/girar/espelhar uma viga atua nos seus dois pilares; copiar reaproveita pilares existentes no destino e ignora vigas e lajes duplicadas
Fase 7: minor (deferred): hachuras, blocos e símbolos, tipos de linha e espessura, cotas alinhadas/angulares/de raio e associativas, aparar/estender para polilinhas e arcos, filete com raio, desfazer por comando agrupado, seleção por polígono, importar IFC/DWG, impressão em escala (layout) a partir do Desenho 2D

Modernização etapas 0–3 (05/12/2026): tela em branco, base DWG/DXF, lançamento com eixos e pavimentos distintos (plano docs/superpowers/plans/2026-12-05-etapas-0-3.md)
Modernização: Ruling: tela do lançamento em QGraphicsView; a aba Desenho 2D continua em matplotlib (lenta com base grande)
Modernização: Ruling: calculadoras antigas abrem sob demanda (menu Cálculos avulsos); a aba Edifício começa vazia
Modernização: Ruling: DWG por conversor externo já instalado (ODA ou cadcraft-cli); testado só com DWG gerado pelo próprio CADCraft, falta um DWG real do AutoCAD
Modernização: Ruling: limite de 95 % de borda com viga para a laje e 5 cm de tolerância de alinhamento de pilar são critérios do construtor, não de norma
Modernização: Ruling: nenhuma fórmula de norma foi alterada; dist\ não foi regerado; sem commit
Modernização: minor (deferred): etapas 4–6 (pilares a partir da base, vista 3D, planta de formas, cálculo em segundo plano, motor, instalador)
Modernização: suíte completa 735 passed, 1 xpassed; autoteste a partir do código OK
Modernização: DWG real do usuário (R14, só linhas, sem unidade declarada) convertido pelo CADCraft e importado: aviso de unidade, metro conferido pela espessura das paredes; fidelidade visual a confirmar pelo usuário

Versão 0.2.0 (30/12/2026): eixos pelo centro das paredes (ortogonais ou livres), guia flutuante, manual em PDF e instalador (desenho docs/superpowers/specs/2026-12-30-eixos-por-parede-e-guia-design.md)
0.2.0: Ruling: parede = par de linhas paralelas (até ~1°) de 5 a 40 cm em volta do clique; limites são critério do construtor, não de norma
0.2.0: Ruling: guia escrito do zero (o do EletricaBIM é GPL); marcas manuais do guia não são gravadas no .ecalc
0.2.0: minor (deferred): vigas inclinadas no cálculo, paredes curvas, detecção de todos os eixos de uma vez

Versão 0.3.0 (30/12/2026): giro de pilares, seta de edição, vistas (3D, elevações, corte), correções autorizadas e edição de barras (desenho docs/superpowers/specs/2026-12-30-giro-vistas-correcoes-barras-design.md)
0.3.0: Ruling: menos aço que o calculado é permitido, com aviso vermelho na janela, na memória e na lista (decisão do usuário)
0.3.0: Ruling: prancha desenha a armadura do cálculo; com barras editadas vale o quadro de ferros, e a prancha diz isso
0.3.0: Ruling: pilar girado em sapata associada, de divisa ou radier entra como quadrado do menor lado, com aviso
0.3.0: minor (deferred): vigas inclinadas, verificação da armadura editada, aumento automático de seções
