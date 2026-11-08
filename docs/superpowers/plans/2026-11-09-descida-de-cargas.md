# EstrutCALC — descida de cargas a partir do modelo do IngeTrazo

> Execução inline, TDD por tarefa, um commit por tarefa.

**Goal:** Ler o modelo 3D aberto no IngeTrazo pela ponte, identificar pilares, vigas, lajes e paredes pelo **nome do grupo ou da camada**, calcular as cargas (peso próprio, ações das lajes, paredes) e descê-las até a base dos pilares, e enviar vigas e pilares aos módulos de cálculo.

**Convenção de nomes (decisão do construtor):** o texto normalizado (sem acento e sem maiúsculas) do nome da **camada** e, se não houver, do **nome do grupo** é procurado: `pilar`/`coluna` → pilar; `viga` → viga; `laje`/`piso` → laje; `parede`/`alvenaria`/`muro` → parede. Grupos sem correspondência são ignorados com aviso.

**Geometria:** cada grupo vira uma caixa envolvente alinhada aos eixos (membros prismáticos alinhados a X/Y/Z); peso próprio pela caixa. Pilar: eixo vertical. Viga: eixo horizontal no maior lado. Laje: placa retangular (lx × ly × espessura). Parede: placa vertical.

**Algoritmo (aproximado e declarado):**
1. Lajes: g = γc·h + g adicional (+ paredes apoiadas sobre a laje, espalhadas pela área) e q (kN/m²), por m². Repartição nas bordas pelas áreas de influência a 45° (triângulos nas bordas menores, trapézios nas maiores); a carga de cada borda vira carga distribuída no trecho da viga que a toca (pela interseção); borda sem viga gera aviso.
2. Vigas: peso próprio linear, cargas das lajes por trecho, paredes sobre a viga (γalv·t·h). Apoios: pilares que tocam a viga (articulados); vigas sem apoios suficientes apoiam-se em vigas perpendiculares que as cruzam (reação vira carga pontual na viga principal). Análise pelo solver 1D já existente, separando g e q.
3. Pilares: reações das vigas + peso próprio + carga do pilar de cima (cadeia vertical); resultado Nk,g e Nk,q na base de cada trecho.
4. Conferência: Σ cargas nas bases dos pilares do térreo ≈ Σ cargas aplicadas (a diferença são bordas sem apoio, avisadas).

**Constantes (conferir):** γconcreto = 25 kN/m³, γalvenaria = 14 kN/m³ (padrão editável), tolerância de contato 0,10 m, 45°.

## Review Focus
- Borda de laje sem viga; viga com um só apoio; pilar sem pilar acima; grupo sem classificação.
- Viga contínua sobre 3 pilares (reações 3wL/8 e 5wL/4).
- Viga secundária apoiada em vigas principais.
- Edifício de dois pavimentos: soma das bases = total aplicado.
- Camada ausente no IngeTrazo, nomes com acento e caixa alta.

### Task 1: classificação e caixas. ### Task 2: descida de cargas. ### Task 3: leitura de camadas pela ponte. ### Task 4: interface e envio aos módulos. ### Task 5: validação no IngeTrazo real, build, tag.
