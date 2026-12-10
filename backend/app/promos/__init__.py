"""Promociones bancarias y de billeteras en supermercados.

Las promos se curan a mano (con ayuda del LLM, ver `extract.py`) en archivos JSON dentro
de `data/`, uno por cadena y mes. Cada promo guarda el link oficial y la fecha en que se
revisó. La app las aplica sobre la lista de compras para mostrar cuánto se ahorra con
cada medio de pago y qué día conviene comprar.
"""
