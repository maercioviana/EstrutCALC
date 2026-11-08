# EstrutCALC — Documento de Projeto

Data: 2026-11-08 · Status: aguardando aprovação

## 1. Intenção e motivo

O autor é engenheiro civil/estrutural brasileiro e usa, no dia a dia, um programa comercial
de cálculo estrutural (família CYPE) para: cálculo geral (pórticos), vigas, lajes, pilares e
relatórios. Ele quer um aplicativo **de código aberto, para Windows, em Python**, que cubra
o mesmo tipo de trabalho, com as normas brasileiras, e que converse com o IngeTrazo
(modelador 3D livre, GPL-3.0, Python 3.12 + PySide6) e com formatos BIM/CAD.

O que ele pediu é "baseado exatamente no software" da pasta `C:\temp\Cype2026.a`. Essa pasta
contém instalador, DLLs protegidas (Sentinel) e um patch de terceiros.
**Decisão: nada daquela pasta é lido, analisado, copiado ou usado.** O EstrutCALC é escrito
do zero, a partir das normas ABNT e de bibliografia de engenharia estrutural. "Equivalente
em função" significa: mesmos tipos de elemento, entradas e saídas, e fluxo de trabalho
semelhante (dados → análise → dimensionamento → detalhamento → relatório). Não significa
interface idêntica nem resultados idênticos ao programa comercial.

Nome: **EstrutCALC**. Licença: **MIT** (escolha do construtor; ver seção 7). Local do
projeto: `C:\temp\EstrutCALC\`.

## 2. Objetivos

1. Calcular e dimensionar, com verificação rastreável à norma (cita-se o item usado):
   - **Concreto armado** — NBR 6118
   - **Aço** — NBR 8800
   - **Madeira** — NBR 7190
   - **Alvenaria estrutural** — NBR 16868
   para os elementos: **vigas, lajes, pilares e pórtico geral** (cada elemento só com os
   materiais que fazem sentido; laje maciça é só de concreto, por exemplo).
2. **Cálculo geral:** análise matricial de pórtico plano (depois espacial), com cargas
   permanentes, variáveis e combinações (NBR 8681).
3. **Relatórios:** memória de cálculo em PDF com dados de entrada, hipóteses, fórmulas,
   verificações, resultados e item da norma citado.
4. **Modelagem 3D** do modelo estrutural dentro do aplicativo (PyVista/VTK).
5. **Interoperabilidade:** IFC (IfcOpenShell), DXF (ezdxf), SKP e DAE (via IngeTrazo) e
   comunicação ao vivo com o IngeTrazo.
6. Cada módulo de cálculo é validado por **testes contra exemplos conhecidos** (livros,
   exemplos da própria norma, soluções analíticas).

## 3. Fora de escopo (por enquanto)

- Reproduzir o visual, os arquivos ou os resultados do programa comercial.
- Ler/escrever o formato de projeto do programa comercial.
- DWG nativo (formato fechado; a ponte é DXF).
- Leitura direta de SKP pelo aplicativo (formato proprietário; passa pelo IngeTrazo ou por IFC/DAE).
- Cargas sísmicas, dinâmica, não linearidade avançada, protensão, fundações (fica para depois).
- Pranchas completas de detalhamento prontas para impressão (só desenho esquemático de armaduras na 1ª versão).

## 4. Antiobjetivos (seria fracasso mesmo funcionando)

- Resultado que não se consegue conferir à mão ou na norma.
- Cálculo "caixa-preta": toda verificação precisa mostrar fórmula, valores e item da norma.
- Qualquer código, arquivo ou lógica copiada do programa comercial ou do patch.
- Aplicar um coeficiente ou critério da norma sem deixar registrado no relatório.

## 5. Restrições

- Windows 10/11, Python 3.12, interface PySide6, gráficos matplotlib, 3D PyVista.
- Unidades internas SI (N, m, Pa); entrada/saída na unidade usual de projeto (kN, kN·m, cm, MPa).
- Textos e relatórios em português do Brasil.
- Aviso permanente no aplicativo e nos relatórios: ferramenta de apoio; o engenheiro
  responsável confere e assina (ART/RRT).
- Dependência de IngeTrazo é opcional: o aplicativo funciona sem ele.

## 6. Arquitetura (o que foi decidido na conversa + o que é escolha do construtor)

Decidido com o autor: Python; Windows; código aberto; módulos para concreto, aço, madeira e
alvenaria; vigas, lajes, pilares, pórtico geral e relatórios; 3D, IFC, DXF, SKP e IngeTrazo.

Estrutura proposta (escolha do construtor; ajustável):

```
EstrutCALC/
  estrutcalc/
    core/        modelo de dados (nós, barras, seções, materiais, cargas, combinações), unidades
    analysis/    solver matricial 2D e 3D, diagramas de esforços
    materials/   concreto/ aco/ madeira/ alvenaria  (propriedades + coeficientes das normas)
    design/      vigas/ lajes/ pilares/ portico/     (dimensionamento por material e elemento)
    report/      geração de PDF (memória de cálculo)
    io/          projeto (.json), ifc, dxf, dae/obj
    bridge/      cliente do IngeTrazo (AI Bridge)
    ui/          janela principal PySide6, editores, vista 2D/3D
  tests/         um conjunto por módulo, com exemplos de referência
  docs/
```

Princípios: o **solver** não conhece normas; os **módulos de dimensionamento** não conhecem a
interface; cada verificação devolve um registro (fórmula, valores, resultado, item da norma)
que o relatório e a tela apenas exibem.

## 7. Integração com o IngeTrazo (verificado na sessão)

- O IngeTrazo está instalado em `C:\Program Files\IngeTrazo`; é GPL-3.0, Python 3.12.10,
  com PySide6, numpy, trimesh e ezdxf; **não** tem ifcopenshell.
- A ponte (AI Bridge / MCP) escuta em `127.0.0.1:4763` e foi testada: consultar o modelo
  funciona (modelo vazio, grupo "Engenheiro").
- Canal de comando: execução de Python no documento aberto (Z para cima, metros, radianos),
  com receitas prontas (`box`, `extrude`, `wall`, `house`, `revolve`…). Cada chamada é um passo
  de desfazer.
- Há ícones de arquivo `.igz` (nativo), `.skp` e `.dae`.
- **O protocolo exato da ponte (porta 4763) ainda precisa ser descoberto pelo construtor.**
  Hoje só se sabe usá-la pelas ferramentas MCP desta sessão. Fase própria de investigação.
- Licença: o EstrutCALC fica MIT enquanto falar com o IngeTrazo só por arquivos e pela ponte,
  sem copiar código dele. Reaproveitar código do IngeTrazo obrigaria a GPL-3.0.

## 8. Roteiro em fases (cada uma entrega algo utilizável)

1. **Base + vigas de concreto + relatório.** Janela principal, projeto em arquivo, materiais,
   viga contínua (solver 1D), diagramas, dimensionamento à flexão e cisalhamento (NBR 6118),
   detalhamento esquemático, PDF.
2. **Lajes maciças de concreto** (momentos, armaduras, flecha).
3. **Pilares de concreto** (flexão composta, esbeltez, efeitos de 2ª ordem simplificados).
4. **Pórtico plano** (solver 2D, combinações, envoltórias) ligado aos dimensionamentos.
5. **Aço** (NBR 8800): vigas, pilares, barras tracionadas e comprimidas.
6. **Madeira** (NBR 7190) e **alvenaria** (NBR 16868).
7. **3D + pórtico espacial.**
8. **IFC e DXF.**
9. **Ponte com o IngeTrazo** (enviar o modelo estrutural para a cena; SKP/DAE via IngeTrazo).

A ordem da fase 5 em diante é palpite do construtor e pode mudar.

## 9. Primeira entrega para aprovar (fase 1)

O usuário informa vão(s), apoios, seção, materiais (concreto fck, aço CA-50) e cargas;
o aplicativo desenha os diagramas de momento e cortante, calcula as armaduras longitudinal e
transversal, mostra cada verificação com o item da NBR 6118 e gera o PDF. Testes cobrem
viga biapoiada e contínua com soluções analíticas e um exemplo de dimensionamento de livro-texto.

## 10. O que fica para o construtor decidir

Biblioteca de PDF (ex.: ReportLab), empacotamento do instalador (ex.: PyInstaller), formato
do arquivo de projeto, convenções de sinais, estrutura interna das pastas, ferramenta de
testes, escolha de elementos finitos de barra.

## 11. Decisões do construtor (minhas; ajustáveis)

- **Fase 1, interface:** formulários + gráficos (não editor gráfico de clicar em vigas). Editor gráfico fica para fase posterior.
- **Fase 1, vigas:** o usuário informa a classe de agressividade ambiental (define cobrimento e fissuração). Cargas: o usuário informa cargas características e o aplicativo combina (NBR 8681, combinações simples). Dimensionamento à flexão por diagrama retangular simplificado, com limites de x/d e redistribuição de momentos; cisalhamento pelo Modelo I (Modelo II depois); armaduras mínima e máxima; ancoragem, emendas e decalagem do diagrama no detalhamento esquemático; flecha e abertura de fissuras (ELS) incluídas como verificações.
- **Relatório:** layout limpo e simples, fórmulas em texto formatado. Modelo próprio do escritório fica para depois.
- **Arquivo de projeto:** quebra de compatibilidade livre até a versão 1.0; depois, versionamento do formato.
- **IngeTrazo:** as fases 1 a 8 não dependem dele; ele é opcional.
- **Licença:** MIT. As bibliotecas LGPL (PySide6, IfcOpenShell) são usadas como bibliotecas instaladas, sem copiar o código delas.

## 12. Edições das normas e referências de validação (pesquisa de 2026-11-08)

Regra do autor: **seguir sempre a última atualização de cada norma.**

| Norma | Edição adotada | Situação da confirmação |
|---|---|---|
| NBR 6118 (concreto) | 2023 (substitui a 2014) | confirmada em várias fontes acadêmicas; checar erratas no catálogo da ABNT |
| NBR 8800 (aço) | 2024 (substitui a 2008) | citada como vigente por fonte de software e artigo acadêmico |
| NBR 7190 (madeira) | última edição, partes 1 a 7 (estados limites) | **não confirmada na pesquisa**; o construtor verifica no catálogo da ABNT antes da fase 6 |
| NBR 16868 (alvenaria) | última edição | **não confirmada na pesquisa**; idem |
| NBR 8681 (ações) | última edição | a confirmar |

Observação importante sobre a NBR 6118:2023, flexão com diagrama simplificado (Motta, Santos e
Couto, UFPel, 2024, apoiado em Araújo, *Curso de Concreto Armado*, 5ª ed., 2023):
λ = 0,8 para fck ≤ 50 MPa e λ = 0,8 − (fck − 50)/400 acima; σcd = αc·ηcc·fcd, com αc = 0,85·η,
η = 1,0 − (fck − 50)/200 acima de 50 MPa e ηcc = (40/fck)^(1/3) ≤ 1,0. Os autores apontam que a
edição 2023 considera a fragilidade do concreto duas vezes para fck > 50 MPa, o que aumenta a
armadura. **O código segue o texto da norma; o texto oficial é pago e o construtor não o leu.
O autor (engenheiro) confere essa leitura.** Para fck ≤ 50 MPa as duas edições dão o mesmo
resultado.

### Exemplo de referência para a fase 1 (candidato)

Dados do estudo da UFPel: seção 30 × 65 cm, d = 61 cm, Md = 200 kN·m. Resolvido pelo construtor
com as fórmulas acima, fck = 30 MPa, CA-50: fcd = 21,43 MPa; σcd = 18,21 MPa; λx = 6,33 cm;
x/d = 0,13; **As = 7,95 cm²**. Esse valor é cálculo do construtor, **não** valor publicado;
vira teste automatizado só depois que o autor confirmar com o livro do Araújo ou outro exemplo seu.
O artigo da UFPel não publica o valor de As, apenas as curvas.

## 13. Interface visual (pedido do autor; substitui a decisão de interface da seção 11)

O autor quer um software visual, com ícones e uma área de trabalho amigável, no estilo do
CYPECAD. **Decisão: mesma organização e fluxo de trabalho de um programa de projeto estrutural
tipo CAD, com identidade visual própria.** Não se copia ícones, imagens, textos de menu nem
o visual do programa comercial (são protegidos); o EstrutCALC usa ícones próprios/abertos.

Layout da janela principal (PySide6):
- **Barra de menus** (Arquivo, Editar, Modelo, Cargas, Calcular, Resultados, Relatório, Ver, Ajuda).
- **Barras de ferramentas com ícones** (conjunto aberto, ex.: Lucide/Tabler, MIT): arquivo,
  desenho (viga, pilar, laje, apoio), cargas, calcular, zoom/pan/ortogonal, 2D/3D.
- **Árvore do projeto** à esquerda: pavimentos, vigas, lajes, pilares, materiais, cargas.
- **Área de trabalho central** com abas: planta do pavimento (2D, com grade e snap), vista 3D,
  diagramas de esforços.
- **Painel de propriedades** à direita: seção, material, cargas, resultados do elemento selecionado.
- **Painel de resultados/mensagens** embaixo: verificações com item da norma, avisos.
- Tema claro e escuro; atalhos de teclado; desfazer/refazer.

Impacto no roteiro: a fase 1 passa a incluir o **editor gráfico** (desenhar viga, apoios e
cargas na planta com o mouse, além de editar por formulário). Isso aumenta bastante a fase 1;
o construtor divide em 1a (janela, árvore, painel, editor de viga por formulário + diagramas)
e 1b (desenho gráfico no canvas 2D). Edição gráfica de edifício completo (vários pavimentos)
fica para as fases seguintes.
