# Giro de pilares, seta de edição, vistas, correções e barras — 0.3.0 (30/12/2026)

Aprovado pelo usuário em 30/12/2026.

- **Giro:** `PilarP.ang` em graus (0 a 180), antes de lançar ou nos selecionados. Vale na planta, nas vistas, no DXF e nas sapatas isoladas. Não muda o cálculo do pilar.
- **Seta:** Esc ou botão direito encerra o comando e volta a "Selecionar"; duplo clique edita o elemento.
- **Vistas** (`core/vistas.py`): 3D, quatro elevações e corte por dois cliques, a partir dos pavimentos reais.
- **Correções** (`core/correcoes.py`): propostas desmarcadas; só as marcadas são aplicadas, num único passo de desfazer.
- **Barras** (`core/ferro.py`, `ui/janela_barras.py`): a edição guarda as barras que valem e a foto do cálculo. Menos aço passa com aviso vermelho. Se o cálculo muda, a edição
  fica, com aviso REVISAR. Gravada no campo opcional `barras` do projeto.
- **Alternativa descartada:** redesenhar as pranchas com as barras editadas. A geometria de cada prancha depende do cálculo; em vez disso, o quadro manda e a prancha avisa.
- **Fora:** vigas inclinadas, verificação com as barras editadas, aumento automático de seções.
