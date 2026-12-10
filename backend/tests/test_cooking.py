"""Reglas fijas de cantidades: los ejemplos que reportó Tomas probando la app."""

from app.cooking.pieces import find_piece
from app.cooking.reference import fix_recipe, guidance, units_to_cook
from app.schemas import Ingredient, Recipe, Unit


def ing(name, quantity, unit="unidad", grams=0.0, buy=None, staple=False):
    return Ingredient(
        name=name,
        quantity=quantity,
        unit=Unit(unit),
        buy_quantity=quantity if buy is None else buy,
        search_query=name,
        pantry_staple=staple,
        grams=grams,
        name_en="x",
    )


def recipe(*ingredients, servings=1):
    return Recipe(
        title="x",
        people=1,
        servings=servings,
        makes="x",
        prep_minutes=10,
        ingredients=list(ingredients),
        steps=[],
        healthy_changes=[],
    )


def by_name(r: Recipe) -> dict[str, Ingredient]:
    return {i.name: i for i in r.ingredients}


def test_no_fractions_of_vegetables():
    r = fix_recipe(
        recipe(
            ing("zapallito", 0.5, grams=90, buy=1),
            ing("zanahoria rallada", 0.25, grams=25, buy=1),
            ing("morrón rojo", 0.25, grams=50, buy=1),
            ing("huevo", 0.5, grams=25, buy=1),
        ),
        "ensalada",
        1,
    )
    got = by_name(r)
    assert got["zapallito"].quantity == 1 and got["zapallito"].grams == 180
    assert got["zanahoria rallada"].quantity == 1 and got["zanahoria rallada"].grams == 100
    assert got["morrón rojo"].quantity == 0.5  # el morrón sí puede ir por la mitad
    assert got["morrón rojo"].buy_quantity == 1
    assert got["huevo"].quantity == 1


def test_grams_follow_the_pieces():
    # El modelo decía "2 papas = 1500 g": se corrige al peso de 2 papas medianas.
    got = by_name(fix_recipe(recipe(ing("papa", 2, grams=1500)), "puré", 1))
    assert got["papa"].grams == 400


def test_bife_de_chorizo_for_two_is_at_least_250_g_each():
    r = fix_recipe(
        recipe(
            ing("bife de chorizo", 300, "g", grams=300, buy=500), ing("sal", 2, "g", 2, staple=True)
        ),
        "bife de chorizo",
        2,
    )
    got = by_name(r)
    assert got["bife de chorizo"].grams == 600
    assert got["bife de chorizo"].buy_quantity >= 600
    assert got["sal"].quantity == 2
    assert r.people == 2


def test_enough_meat_is_left_alone():
    r = fix_recipe(recipe(ing("bife de chorizo", 700, "g", grams=700)), "bife de chorizo", 2)
    assert by_name(r)["bife de chorizo"].quantity == 700


def test_broth_is_not_the_meat():
    r = fix_recipe(
        recipe(
            ing("caldo de pollo", 500, "ml", grams=500),
            ing("pechuga de pollo", 150, "g", grams=150),
        ),
        "wok de verduras con pollo",
        2,
    )
    got = by_name(r)
    assert got["caldo de pollo"].quantity == 500
    assert got["pechuga de pollo"].quantity == 340  # 170 g por persona


def test_whole_dishes_are_cooked_whole():
    assert units_to_cook("tortilla de papas", 1) == 1
    assert units_to_cook("tarta de verduras", 6) == 2
    assert units_to_cook("bife de chorizo", 2) == 0
    r = fix_recipe(recipe(ing("papa", 5, grams=1000), servings=1), "tortilla de papas", 1)
    assert r.servings == 4  # una tortilla entera rinde 4 aunque coma uno


def test_guidance_mentions_the_whole_dish_and_per_person_amounts():
    tarta = guidance("tarta de verduras", 1)
    assert "entero" in tarta and "zapallitos" in tarta
    bife = guidance("bife de chorizo", 2)
    assert "600 g en total" in bife
    assert guidance("algo raro que no existe", 2) == ""


def test_find_piece():
    assert find_piece("Cebollas de verdeo")[0] == "cebolla de verdeo"
    assert find_piece("2 zanahorias ralladas")[0] == "zanahoria"
    assert find_piece("puré de tomate") is None
    assert find_piece("Morrones rojos")[0] == "morron"
