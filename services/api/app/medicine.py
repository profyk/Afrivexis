"""Medicine is never sold here. Clear cases are refused while the seller types; a person still looks at everything in the health industry, because words cannot catch it all."""
import re

from .errors import invalid

# Names of medicines, and words that only make sense for medicine. Furniture and packaging, such as a medicine trolley or pill bottles, must pass.
NAMES = r"antibiotics?|amoxicillin|penicillin|insulin|ozempic|wegovy|mounjaro|semaglutide|tirzepatide|viagra|sildenafil|cialis|tadalafil|tramadol|codeine|morphine|fentanyl|oxycodone|diazepam|xanax|alprazolam|zolpidem|misoprostol|mifepristone|antiretrovirals?|botox|anabolic steroids?|vaccines?"
MADE = r"(?:abortion|slimming|weight[- ]loss|sleeping|diet|pain|enlargement)\s+(?:pills?|tablets?|injections?|capsules?)|prescription\s+(?:medicines?|drugs|medication)|(?:cures?|heals?)\s+(?:hiv|aids|cancer|diabetes|tb|tuberculosis|covid)"
AROUND = r"(?!\s+(?:fridges?|freezers?|refrigerators?|boxes|box|carriers?|coolers?|bags?|bottles?|trolleys?|cabinets?|cold|storage|transport|labels?|packaging|tests?|training))"
MEDICINE = re.compile(rf"\b(?:(?:{NAMES}){AROUND}|{MADE})\b", re.I)


def refuse_medicine(name: str, *more: str | None) -> None:
    """The name says what is for sale. A description may mention medicine, for example a fridge that keeps vaccines cold, so only clear offers count there."""
    if MEDICINE.search(name) or any(re.search(rf"\b(?:{MADE})\b", t, re.I) for t in more if t):
        raise invalid("name", "Medicine can't be sold on Afrivexis. Buyers get it from a licensed pharmacy, clinic or doctor.")
