# EstrutCALC 0.1 — uso básico

1. Abra `EstrutCALC.exe` (ou `python -m estrutcalc.ui.app` no ambiente de desenvolvimento).
2. No painel **Propriedades** (direita) informe vãos (separados por `;`, em metros), balanço, apoio
   inicial, seção b × h (cm), classe de agressividade, fck (MPa) e cargas g e q (kN/m).
3. Pressione **F5** (Calcular). A aba **Diagramas** mostra M, V e flecha; o painel inferior lista cada
   verificação com fórmula, valores e item da norma (NBR 6118:2023).
4. **Relatório → Gerar memória de cálculo (PDF)** cria a memória de cálculo.
5. **Arquivo → Salvar** grava o projeto em `.ecalc`. Ctrl+Z / Ctrl+Y desfazem e refazem edições.

Limites da fase 1a: viga de seção retangular com armadura simples; carga uniforme em todo o
comprimento; sem fissuração (ELS-W); sem desenho com mouse (fase 1b).
Ferramenta de apoio; o engenheiro responsável confere e assina (ART/RRT).
