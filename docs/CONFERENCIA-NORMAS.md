# EstrutCALC — checklist de conferência das normas

**Leia antes de usar em projeto.** O EstrutCALC é ferramenta de apoio: o engenheiro responsável confere os
resultados e assina (ART/RRT). Os textos oficiais da ABNT são pagos e **não foram lidos**. Cada valor abaixo veio de
uma de três origens:

- **A — fonte aberta:** conferido em material público que aplica a norma (citado na coluna "Fonte").
- **M — de memória:** escrito pelo construtor a partir do conhecimento da norma; **precisa de conferência**.
- **E — edição anterior:** formulação de edição que já foi substituída; **precisa ser atualizada**.

Os valores ficam em constantes nomeadas (arquivo indicado). Para ajustar, edite a constante e rode `pytest`: os testes
dizem o que mais depende dela. Cada `Check` do relatório já cita a edição/origem.

## Edições adotadas

| Norma | Edição pedida | Situação no código |
|---|---|---|
| NBR 6118 (concreto) | 2023 | A para λ, η, ηcc do diagrama simplificado; **M** para o resto (muitos itens vêm da 2014, que a 2023 manteve em boa parte) |
| NBR 8800 (aço) | 2024 | **E**: formulação da 2008 (a 2024 mudou limites de classificação e outros pontos; não obtidos) |
| NBR 7190 (madeira) | Parte 1:2022 | **Misto**: A para kmod = kmod,1·kmod,2 (0,70 longa/umidade 1), kM = 0,7, γg 1,4, γq 1,5, ψ2 0,3, fmd = fc0d; **E** (1997, cancelada) para γw, demais kmod, classes, estabilidade (λ ≤ 80), cisalhamento, L/200 |
| NBR 16868 (alvenaria) | Partes 1 a 3:2020 | **A** para fk = 0,7·fpk, γm = 2,0, estádio III, tabela fbk→fpk; **M** para redutor R, λ ≤ 24, cisalhamento |
| NBR 8681 (ações) | última | **M** |

## Concreto armado (NBR 6118:2023)

| Item | Valor usado | Onde | Origem | Fonte / observação |
|---|---|---|---|---|
| λ, η, ηcc (diagrama retangular simplificado) | λ = 0,8 (≤ 50 MPa); η = 1 − (fck−50)/200; ηcc = (40/fck)^(1/3) ≤ 1 | `materials/concreto.py` | A | Motta, Santos e Couto (UFPel, 2024), apoiado em Araújo (2023); o artigo critica a dupla consideração acima de 50 MPa |
| fct,m, fct,inf, Eci, Ecs | 0,3·fck^(2/3); 0,7·fct,m; 5600·√fck; αi = 0,8 + 0,2·fck/80 | `materials/concreto.py` | M | itens 8.2.5 e 8.2.8 |
| γc, γs, Es | 1,4; 1,15; 210 GPa | `materials/` | M | |
| Limite x/d | 0,45 (≤ 50 MPa); 0,35 (> 50 MPa) | `design/flexao.py` | M | item 14.6.4.3 |
| ρmin (tabela 17.3) | 0,150 … 0,256 % (fck 20…90) | `design/flexao.py` | M | item 17.3.5.2.1 |
| Cisalhamento, Modelo I | VRd2 = 0,27·αv2·fcd·b·d, αv2 = 1 − fck/250; Vc = 0,6·fctd·b·d; Asw/s = (Vd − Vc)/(0,9·d·fywd); ρsw,min = 0,2·fct,m/fywk; fywd ≤ 435 MPa | `design/cisalhamento.py` | M | item 17.4.2.2 |
| Combinações | γg = γq = 1,4; ψ2 = 0,3 (ELS); ψ0 q = 0,5 e vento = 0,6 | `design/combinacoes.py`, `core/calculo.py`, `core/calculo_portico.py` | M | ψ depende do uso (tab. 11.2) |
| Cobrimentos | viga e pilar I–IV: 2,5/3,0/4,0/5,0 cm; laje: 2,0/2,5/3,5/4,5 cm; d ≈ h − c − 1,5 cm | `core/calculo.py`, `core/calculo_laje.py`, `core/calculo_pilar.py` | M | tabela 7.2 |
| Laje: ν, h mín., As,min, espaçamento | ν = 0,2; h ≥ 8 cm; As,min = 0,67·ρmin (positiva); s ≤ min(2h; 20 cm); bitolas 6,3–12,5 com s ≥ 8 cm | `core/calculo_laje.py`, `design/armadura.py` | M | itens 8.2.9, 13.2.4.1, 19.3.3.2, 20.1 (s ≥ 8 cm é critério do construtor) |
| Laje: análise | placa fina por diferenças finitas (não tabelas) | `analysis/laje_fd.py` | — | validada contra Navier e Timoshenko (≤ 3 %) |
| Pilar: esbeltez e 2ª ordem | αb = 0,6 + 0,4·MB/MA ≥ 0,4; λ1 = (25 + 12,5·e1/h)/αb em [35; 90]; M1d,min = Nd·(0,015 + 0,03·h); 1/r = 0,005/(h(ν+0,5)) ≤ 0,005/h; λ ≤ 90 | `design/pilar.py`, `core/calculo_pilar.py` | M | item 15.8 |
| Pilar: armadura | As,min = máx(0,15·Nd/fyd; 0,4 %·Ac); As,max = 8 %; dim. mín. 19 cm (γn não aplicado); espaçamento livre ≥ 2,3 cm; estribos φt ≥ máx(5; φl/4), s ≤ mín(20 cm; menor lado; 12φl) | `core/calculo_pilar.py` | M | itens 17.3.5.3.1, 13.2.3, 18.4.3 |
| Pilar: capacidade | parábola-retângulo εc2 = 2‰, εcu = 3,5‰, n = 2 (fck ≤ 50); aço bilinear; domínios 2–5; interação oblíqua linear (α = 1, conservadora) | `design/secao_pilar.py` | M | fck > 50 MPa recusado |

## Aço (NBR 8800 — formulação 2008)

Todos em `design/aco_nbr8800.py` (`PARAMETROS`), origem **E**. Itens: γa1 = 1,10; γa2 = 1,35; σr = 0,3·fy;
FLA λp = 3,76·√(E/fy), λr = 5,70·√(E/fy); FLM λp = 0,38·√(E/fy), λr = 0,83·√(E/(fy−σr)) laminado e 0,95·√(E·kc/(fy−σr))
soldado, Mcr = 0,69·E·W/λ² (laminado) e 0,90·E·kc·W/λ² (soldado), kc = 4/√(h/tw) em [0,35; 0,76]; FLT λp = 1,76·√(E/fy),
λr = 1,38·√(Iy·J)/(ry·J·β1)·√(1+√(1+27·Cw·β1²/Iy)), Mcr com 0,039; Mp ≤ 1,5·W·fy; χ de curva única (0,658^λ0² e
0,877/λ0², limite 1,5); Q (tabela F.1/F.2, Qa com σ = fy); cortante com kv = 5 (λp = 1,10·√(kv·E/fy), λr = 1,37·√(kv·E/fy));
interação 5.5.1.2; esbeltez máxima 200 (compressão) e 300 (tração); flecha L/350; E = 200 GPa, G = 77 GPa;
A36 = 250/400 MPa, A572 Gr.50 = 345/450 MPa. **A NBR 8800:2024 alterou limites de esbeltez/classificação:** confira esta
lista contra a edição 2024.

## Madeira (NBR 7190)

Em `design/madeira_nbr7190.py` e `materials/madeira.py`. **A (2022):** kmod = kmod,1·kmod,2; longa duração + umidade 1 = 0,70
(artigo de Menezes et al., BioResources 17(3), 2022); kM = 0,7; γg = 1,4/1,0; γq = 1,5; ψ2 = 0,3; fmd = fc0d.
**E (1997):** γwc = 1,4, γwt = γwv = 1,8; kmod,1 = 0,6/0,7/0,8/0,9/1,1; kmod,2 = 1,0 (umidade 1–2) e 0,8 (3–4); classes C20/C30/C40/C60
de dicotiledôneas (fc0k, fv0k, Ec0,m); ft0k = fc0k (escolha conservadora do construtor); λ ≤ 40 curta, 40 < λ ≤ 80
medianamente esbelta, ea = L0/300, ed = e1·FE/(FE − Nd); λ > 80 não verificada; cisalhamento τ = 1,5·V/A; flecha L/200.
**A 2022 mudou consideravelmente as equações de estabilidade:** esse trecho é o mais importante de atualizar.

## Alvenaria (NBR 16868-1:2020)

Em `design/alvenaria_nbr16868.py`. **A (TCC UFCG, 2023, que aplica a norma):** fk = 0,70·fpk (bloco 190 mm / junta 10 mm), 0,85·fppk,
0,60·fpk para tijolos, fator 0,80 no argamassamento parcial; γm = 2,0; tabela fbk→fpk 4→3,2; 8→6,0; 12→8,4; 16→10,4 MPa; estádio III
(encurtamento 0,30 %, alongamento do aço 1 %, bloco retangular 0,8·x com fd, x < 0,23·d domínio 2); bf ≤ 6t (aba, não usado).
**M:** R = 1 − (λ/40)³, λ = hef/t ≤ 24, hef = h (topo travado) ou 2h (livre); parede não armada por tensões (sem tração e σmáx ≤ fd);
cisalhamento fvk = fvk0 + 0,5·σ ≤ limite (fvk0 e limite são digitados; os padrões 0,15 e 1,4 MPa são exemplos); γm do cisalhamento = 2,0.

## Pórtico plano e 3D

Rigidez bruta (Ecs·I), estrutura tratada como indeslocável (sem γz); combinações ELU (1,4g + 1,4q; com vento ψ0 = 0,6/0,5; 1,0g + 1,4w);
deslocamento lateral H/1700 (informativo); peso específico 25 kN/m³; vento como forças nodais no pilar da esquerda. IFC4 em metros,
DXF em metros ($INSUNITS = 6). Nada disso é normativo, mas os coeficientes de combinação acima são **M**.

## Validações já feitas (não substituem a conferência)

- Solvers contra soluções fechadas: viga contínua (qL²/8, 5qL/4), pórtico simétrico engastado (qL²/18, 5qL²/72), placa
  (Navier e Timoshenko), capacidade de seção de pilar (compressão pura analítica e bloco retangular independente).
- IFC conferido com o motor geométrico do IfcOpenShell (caixas e unidade); DXF por ida e volta; ponte do IngeTrazo no app real.
- O teste `test_exemplo_do_spec_secao_12` (As = 7,95 cm², viga 30×65, Md = 200 kN·m, fck 30) é um cálculo do construtor, não um valor
  publicado: está marcado `xfail` até você confirmá-lo com o livro do Araújo ou um exemplo seu.

## O que fazer, em ordem de importância

1. NBR 8800:2024 (aço): atualizar `PARAMETROS` e as fórmulas de classificação.
2. NBR 7190-1:2022 (madeira): atualizar γw, kmod, classes e as equações de estabilidade.
3. NBR 6118:2023: conferir os itens **M** da tabela acima, em especial cisalhamento, armadura mínima, pilar (15.8) e ψ.
4. NBR 16868-1:2020: conferir R, λ máximo e cisalhamento.
5. Confirmar o exemplo de 7,95 cm² e tirar o `xfail`.
