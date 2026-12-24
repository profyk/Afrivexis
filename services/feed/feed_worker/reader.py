"""Understands a post by its own words, without any outside service.

It works like a careful reader with a dictionary: a word in the title says more than a word in the text, a longer phrase says more than a short one, and a word that is in every notice says nothing.
The answer is a list of tags: `t:` a topic people can choose, `s:` an industry, `w:` a telling word. The ranking compares those with a person, see rank.py."""
from __future__ import annotations

import math
import re
from collections import Counter
from collections.abc import Iterable, Mapping
from functools import lru_cache
from typing import NamedTuple

TITLE, BODY, ENOUGH, MOST_WORDS, LONGEST = 3, 1, 3, 8, 6000

# Words that point to an industry. An industry that the merchant or our team chose always counts, these find the others.
INDUSTRY: dict[str, tuple[str, ...]] = {
    "agriculture": ("agriculture", "agricultural", "agri", "agribusiness"), "farming": ("farm", "farmer", "farming", "crop", "harvest", "livestock", "cattle", "poultry", "vegetable", "maize", "grain", "goat", "sheep", "avocado", "irrigation"),
    "agri_inputs": ("tractor", "fertiliser", "fertilizer", "seedling", "animal feed", "farm equipment", "pesticide"), "agro_processing": ("food processing", "milling", "bakery", "bread", "juice", "dairy", "abattoir", "packaged food"),
    "construction": ("construction", "contractor", "cidb", "infrastructure"), "building_works": ("building work", "renovation", "refurbishment", "roof", "plumbing", "paving", "painting of", "carpentry"), "civil_works": ("road", "bridge", "earthworks", "civil works", "storm water", "stormwater", "gravel"),
    "education": ("education", "teacher", "learner", "school", "university", "college"), "schools": ("classroom", "textbook", "stationery", "school furniture"), "training": ("training provider", "facilitator", "skills programme", "learnership"),
    "energy": ("electricity", "energy", "power station", "substation", "generator"), "electrical": ("electrical", "electrician", "cabling", "transformer", "street light"), "renewables": ("solar", "wind farm", "battery storage", "renewable", "biogas", "green hydrogen", "inverter"),
    "finance_services": ("insurance", "banking", "microfinance", "audit services", "accounting"), "fishing": ("fishing", "fishery", "fisheries", "ocean economy"), "fish_farming": ("aquaculture", "fish farm", "tilapia"), "fish_catch": ("trawler", "fish processing", "cold store for fish"),
    "forestry": ("forestry", "timber", "sawmill", "plantation"), "health": ("health", "hospital", "clinic", "patient"), "medical_supplies": ("medical supplies", "medical equipment", "surgical", "ppe", "glove", "wheelchair"), "medicines": ("medicine", "pharmacy", "pharmaceutical", "vaccine"), "health_services": ("nurse", "nursing", "ambulance", "laboratory test"), "care": ("creche", "early childhood", "old age home", "care worker"),
    "ict": ("ict", "information technology", "telecoms", "digital"), "software": ("software", "website", "mobile app", "database", "programmer", "developer", "cloud service", "data analysis"), "hardware": ("laptop", "computer", "server", "printer", "network equipment"), "telecoms": ("fibre", "broadband", "cell tower", "wi-fi", "wifi", "satellite"),
    "logistics": ("logistics", "transport of", "supply chain"), "freight": ("freight", "haulage", "truck", "trucking", "container", "rail"), "courier": ("courier", "parcel", "delivery service"), "aviation": ("aviation", "airport", "aircraft", "air cargo"), "maritime": ("shipping", "vessel", "harbour", "port", "maritime"), "passenger": ("taxi", "bus service", "commuter", "scholar transport"), "warehousing": ("warehouse", "warehousing", "cold storage", "cold store", "storage space"),
    "manufacturing": ("manufacturing", "manufacturer", "factory", "production line"), "building_materials": ("cement", "brick", "steel roof", "tile", "sand and stone"), "chemicals": ("chemical", "plastic", "paint", "detergent"), "furniture": ("furniture", "desk", "shelf", "shelves", "chair", "cabinet"), "machines": ("machinery", "machine", "electronics", "pump"), "metals": ("steel", "welding", "metalwork", "fabrication", "aluminium", "engineering works"), "textiles": ("clothing", "textile", "uniform", "garment", "fabric", "sewing"),
    "media": ("creative industry", "creative industries", "design agency", "advertising agency"), "fashion_craft": ("fashion", "craft", "jewellery", "beadwork"), "film_music": ("film", "music", "video production", "broadcasting", "radio"), "sport": ("sport", "stadium", "football", "gym"),
    "mining": ("mining", "mine"), "minerals": ("mineral", "gold", "platinum", "copper", "manganese", "chrome", "lithium", "cobalt", "iron ore", "coal"), "mining_services": ("drilling", "blasting", "exploration", "mine safety"), "oil_gas": ("oil and gas", "petroleum", "diesel", "natural gas", "pipeline", "refinery", "lpg"),
    "personal": ("hair salon", "beauty", "barber", "laundry", "domestic worker"), "professional": ("professional services", "legal services", "valuation"), "consulting": ("consultant", "consulting", "consultancy", "feasibility study", "advisory"), "hire": ("equipment hire", "plant hire", "rental of"), "security_cleaning": ("security services", "security guard", "guarding", "cleaning services", "cleaning of"), "staffing": ("recruitment", "staffing", "labour hire"),
    "property": ("property", "housing", "real estate", "office space", "rental space", "student accommodation"), "retail": ("wholesale", "retail"), "retailing": ("shop", "supermarket", "spaza", "store front"), "wholesale": ("distributor", "bulk supply", "wholesaler"),
    "tourism": ("tourism", "tourist", "safari", "travel agency"), "events": ("event management", "festival", "exhibition stand", "conference venue"), "hospitality": ("hotel", "guest house", "restaurant", "catering", "accommodation for", "lodge"),
    "vehicles": ("motor vehicle", "vehicle", "automotive"), "vehicle_repair": ("tyre", "mechanic", "spare parts", "panel beating", "vehicle maintenance"), "vehicle_sales": ("vehicle sales", "car dealer"),
    "waste": ("waste",), "recycling": ("recycling", "recycled", "scrap", "reuse"), "waste_collection": ("refuse", "waste collection", "landfill", "waste removal"),
    "water": ("water supply", "water"), "boreholes": ("borehole", "irrigation", "windmill"), "sanitation": ("sanitation", "sewer", "sewage", "toilet", "septic"), "water_treatment": ("water treatment", "purification", "desalination"),
}
# The larger places of each province. A notice often names the town and not the province.
PLACES: dict[tuple[str, str], tuple[str, ...]] = {
    ("ZA", "EC"): ("eastern cape", "gqeberha", "port elizabeth", "east london", "mthatha", "buffalo city", "nelson mandela bay", "makhanda", "komani", "bhisho"),
    ("ZA", "FS"): ("free state", "bloemfontein", "mangaung", "welkom", "bethlehem", "sasolburg", "kroonstad"),
    ("ZA", "GP"): ("gauteng", "johannesburg", "pretoria", "tshwane", "ekurhuleni", "soweto", "sandton", "midrand", "germiston", "vereeniging", "sedibeng", "emfuleni"),
    ("ZA", "KZN"): ("kwazulu-natal", "kwazulu natal", "kzn", "durban", "ethekwini", "pietermaritzburg", "richards bay", "umhlathuze", "newcastle", "ladysmith", "msunduzi"),
    ("ZA", "LP"): ("limpopo", "polokwane", "tzaneen", "thohoyandou", "musina", "lephalale", "mokopane", "giyani", "sekhukhune", "vhembe", "phalaborwa"),
    ("ZA", "MP"): ("mpumalanga", "mbombela", "nelspruit", "emalahleni", "witbank", "secunda", "ermelo", "middelburg"),
    ("ZA", "NC"): ("northern cape", "kimberley", "upington", "sol plaatje", "springbok", "kathu", "kuruman"),
    ("ZA", "NW"): ("north west province", "north-west province", "mahikeng", "mafikeng", "rustenburg", "klerksdorp", "potchefstroom", "brits", "vryburg", "bojanala"),
    ("ZA", "WC"): ("western cape", "cape town", "stellenbosch", "paarl", "george municipality", "george airport", "worcester", "saldanha", "mossel bay", "knysna"),
}
# The law gives these special protection. A post about them can be in the feed, but nobody's feed ever learns from it.
SENSITIVE = ("hiv", "aids", "tuberculosis", "cancer", "pregnant", "pregnancy", "abortion", "mental health", "depression", "suicide", "therapy", "counselling", "addiction", "rehabilitation centre", "disability", "disabled", "wheelchair", "church", "mosque", "synagogue", "temple", "christian", "muslim", "islamic", "hindu",
             "jewish", "halal", "kosher", "religious", "faith", "prayer", "trade union", "political party", "election campaign", "ethnic", "tribe", "refugee", "asylum", "gay", "lesbian", "lgbt", "gender-based violence", "abuse survivor", "criminal record")
SENSITIVE_INDUSTRIES = {"health", "health_services", "medical_supplies", "medicines", "care"}
FOR = {"first_business": "start", "township_rural": "rural"}  # for whom an opportunity is, in the names of our topics
LESSONS = {"compliance": "win_tenders", "invest": "investors", "saving": "money", "debt": "money", "banking": "money", "insurance": "money", "business": "growth"}
SENSITIVE_LESSONS = {"wellbeing", "living", "character"}
# Everyday and office words. They are in nearly every notice.
PLAIN = frozenset("""a about above across after again against all along also always am among an and any are around as at away back based be became because been before being below between both but by came can cannot come could day days did different do does doing done down due during each early easy either else end enough etc even ever every few find
 first for found free from full further get give given go going good great had has have having he help her here hers high him his how however if in include included includes including into is it its itself just keep kind know last late later least less let like long look made main make makes making many may me mean might more most much must my near need needed needs never new next no nor not nothing now of off
 often old on once one only open or other others our out over own part people per place please put rather read ready real really right run said same say see seen set several she should show since small so some someone something soon still such take taken than that the their them then there these they thing things this those three through time times to today together too two under until up us use used useful using very want was way we week weeks well
 were what when where whether which while who whole whom whose why will with within without work working would year years yes yet you your yours
 four five six seven eight nine ten eleven twelve twenty thirty forty fifty sixty seventy eighty ninety hundred thousand million first second third january february march april june july august september october november december monday tuesday wednesday thursday friday saturday sunday daily weekly monthly yearly bring check waiting looking earn fitting
 africa african afrivexis demo made-up record nobody offering accordance annexure appointment appoint appointed apply application applications approved area authority available bid bidder bidders bids bidding briefing business businesses category client close closed closes closing closure code company companies compulsory conditions contact contract contractor contractors contracts date department deliver delivery description details district document documents email form general government information invitation invited invites item items
 local management metropolitan ministry month months municipal municipality national notice number offer office official opportunity order panel period portal post price prices procurement proposal proposals project projects provide provided provider providers provision province provincial public purchase quotation quotations quote quotes reference region regional registered request requested require required requirement requirements requires responsible scope section select service services session site south specification specifications state submission submit submitted supplier suppliers
 supply tender tenderer tenders term terms total town unit units valid various via visit website www http https""".split())
WORD = re.compile(r"[a-z][a-z-]{2,30}[a-z]")


class Known(NamedTuple):
    """What the reader has to know, read once for a whole batch."""
    topics: Mapping[str, tuple[tuple[str, ...], tuple[str, ...]]]   # code -> (groups it brings, words)
    parents: Mapping[str, str | None]                               # industry -> the industry it is part of
    regions: Mapping[tuple[str, str], object]                       # (country, code) -> id
    names: Mapping[str, tuple[tuple[str, object], ...]]             # country -> (name of a region, id)
    words: Mapping[str, int]                                        # word -> posts it is in
    posts: int


class Read(NamedTuple):
    tags: list[str]
    region: object | None
    sensitive: bool


def plain(text: str) -> str:
    return " ".join(text.lower().replace("’", "'").split())


@lru_cache(maxsize=4096)
def _pattern(phrase: str) -> re.Pattern[str]:
    # "farm" finds "farms", and never "pharmacy". A phrase with a space may break over a hyphen.
    return re.compile(rf"(?<![a-z]){re.escape(phrase).replace(chr(92) + ' ', '[ -]')}(?:s|es)?(?![a-z])")


def _points(phrases: Iterable[str], title: str, body: str) -> int:
    """A phrase in the title is enough by itself. In the text it takes several different ones, or one that is long and so hardly ever there by accident."""
    n = 0
    for p in phrases:
        find = _pattern(p)
        if p in title and find.search(title):
            n += TITLE
        elif p in body and find.search(body):
            n += BODY + (" " in p)
    return n


def stem(word: str) -> str:
    """One form for singular and plural, so that "trucks" and "truck" are the same interest."""
    if word.endswith("ies") and len(word) > 5:
        return word[:-3] + "y"
    if word.endswith(("ss", "us", "is")) or not word.endswith("s"):
        return word
    return word[:-2] if word.endswith(("ches", "shes", "xes", "sses")) else word[:-1]


def words(title: str, body: str) -> dict[str, int]:
    """Every word that is not an everyday word, and how much it weighs here."""
    seen = Counter[str]()
    for text, weight in ((plain(title), TITLE), (plain(body)[:LONGEST], BODY)):
        for w in WORD.findall(text):
            if w not in PLAIN and (s := stem(w)) not in PLAIN:
                seen[s] += weight
    return seen


def telling_words(title: str, body: str, known: Known) -> list[str]:
    """The words that set this post apart: often here, seldom elsewhere."""
    rare = {w: min(n, 9) * math.log((known.posts + 2) / (known.words.get(w, 0) + 1)) for w, n in words(title, body).items()}
    return sorted((w for w in rare if rare[w] > 0), key=lambda w: (-rare[w], w))[:MOST_WORDS]


def read(known: Known, *, group: str, title: str, text: str = "", industries: Iterable[str] = (), country: str | None = None, place: str = "", groups_for: Iterable[str] = (), lesson: str | None = None) -> Read:
    """`industries` are the ones that a person chose for this post, so they are never doubted."""
    t, b = plain(title), plain(text)[:LONGEST]
    given = [i for i in dict.fromkeys(industries) if i in known.parents]
    found = [i for i, phrases in INDUSTRY.items() if i in known.parents and i not in given and _points(phrases, t, b) >= ENOUGH]
    points = {i: _points(INDUSTRY[i], t, b) for i in found}
    sectors = dict.fromkeys(given + sorted(found, key=lambda i: (-points[i], min((at for p in INDUSTRY[i] if (at := t.find(p)) >= 0), default=len(t))))[:3])
    for i in list(sectors):  # part of farming is also agriculture
        if p := known.parents[i]:
            sectors[p] = None
    meant = {*(FOR.get(g, g) for g in groups_for), LESSONS.get(lesson or "", lesson)}
    topics = [c for c, (kinds, phrases) in known.topics.items() if group in kinds or c in meant or _points(phrases, t, b) >= ENOUGH]
    region = None
    if country:
        where = plain(place)
        for look in (where, t, b):
            hits = {rid for (c, code), names in PLACES.items() if c == country and (rid := known.regions.get((c, code))) and any(n in look and _pattern(n).search(look) for n in names)}
            hits |= {rid for n, rid in known.names.get(country, ()) if n in look and (n != "north west" or look is where) and _pattern(n).search(look)}
            if len(hits) == 1:  # two provinces in one notice means that it is not about one of them
                region = hits.pop()
            if hits or region:
                break
    private = bool(SENSITIVE_INDUSTRIES & set(sectors)) or lesson in SENSITIVE_LESSONS or "disabled_people" in groups_for or any((w in t and _pattern(w).search(t)) or (w in b and _pattern(w).search(b)) for w in SENSITIVE)
    return Read([*(f"t:{c}" for c in topics), *(f"s:{s}" for s in sectors), *(f"w:{w}" for w in telling_words(title, text, known))], region, private)
