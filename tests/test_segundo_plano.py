import threading

import pytest

from empleofacil.presentation.segundo_plano import iterar_en_segundo_plano


def test_entrega_los_elementos_en_orden_y_desde_otro_hilo():
    hilos_productores: list[int] = []

    def producir():
        for numero in range(3):
            hilos_productores.append(threading.get_ident())
            yield numero

    assert list(iterar_en_segundo_plano(producir)) == [0, 1, 2]
    assert threading.get_ident() not in hilos_productores
    assert len(set(hilos_productores)) == 1  # Todo el turno en un único hilo.


def test_los_errores_del_hilo_se_relanzan_en_quien_consume():
    def producir():
        yield "primero"
        raise ValueError("fallo en el hilo")

    elementos = []
    with pytest.raises(ValueError, match="fallo en el hilo"):
        for elemento in iterar_en_segundo_plano(producir):
            elementos.append(elemento)
    assert elementos == ["primero"]
