"""Sapata isolada como elemento detalhado (ferros N1/N2, concreto e fôrma) para a lista de materiais."""
from estrutcalc.core.calculo_sapata import ResultadoSapata
from estrutcalc.core.ferro import ElementoDetalhado, editavel
from estrutcalc.core.prancha_sapata import ferros_sapata


@editavel
def elemento_sapata(r: ResultadoSapata) -> ElementoDetalhado:
    sp = r.sapata
    return ElementoDetalhado(sp.nome, "sapata", ferros_sapata(r), r.A * r.B * r.h, 2 * (r.A + r.B) * r.h,
                             [] if r.ok else ["sapata não atende a todas as verificações"])
