import json, math
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path

CATALOGUE = Path(__file__).parent / "catalogue.json"

@dataclass(frozen=True)
class Produit:
    ref: str
    nom: str
    surface_m2: Decimal
    prix_centimes: int
    stock: int

@dataclass(frozen=True)
class Ligne:
    produit: Produit
    quantite: int
    total_centimes: int

def charger_catalogue(chemin=CATALOGUE):
    lignes = json.loads(Path(chemin).read_text(encoding="utf-8"))
    return {p["ref"]: Produit(p["ref"], p["nom"], Decimal(p["surface_m2"]), p["prix_centimes"], p["stock"])
            for p in lignes}

def plaques_pour_surface(surface_m2, produit):
    """Nombre de plaques entières pour couvrir la surface (arrondi au-dessus)."""
    surface = Decimal(str(surface_m2))
    if surface <= 0:
        raise ValueError("La surface doit être positive.")
    return math.ceil(surface / produit.surface_m2)

def construire_ligne(catalogue, ref, quantite=None, surface_m2=None):
    """Retourne (ligne, None) ou (None, message d'erreur à montrer au client)."""
    produit = catalogue.get(ref.upper())
    if produit is None:
        return None, f"Référence inconnue : {ref}."
    if (quantite is None) == (surface_m2 is None):
        return None, "Indiquez soit une quantité, soit une surface."
    try:
        if quantite is None:
            quantite = plaques_pour_surface(surface_m2, produit)
        if int(quantite) != quantite or quantite <= 0:
            raise ValueError("La quantité doit être un entier positif.")
    except (ValueError, ArithmeticError) as e:
        return None, str(e)
    quantite = int(quantite)
    if quantite > produit.stock:
        return None, f"Stock insuffisant pour {produit.ref} : {produit.stock} disponible(s), {quantite} demandé(s)."
    return Ligne(produit, quantite, quantite * produit.prix_centimes), None

def euros(centimes):
    entier, reste = divmod(centimes, 100)
    return f"{entier:,}".replace(",", " ") + f",{reste:02d} €"