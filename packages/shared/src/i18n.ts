/**
 * Interface words. English is complete. The other languages cover menus and main actions, and are drafts
 * until a fluent speaker checks them. Staff can correct any of them in the admin panel without a release.
 */
export const en = {
  "nav.feed": "News feed", "nav.opportunities": "Opportunities", "nav.companies": "Companies", "nav.sectors": "Industries", "nav.start": "Start here", "nav.learn": "Learn", "nav.investment": "Investors", "nav.funding": "Funding", "nav.menu": "Menu", "nav.close": "Close", "nav.home": "Home", "nav.messages": "Messages", "nav.saved": "Saved", "nav.account": "Account", "nav.workspace": "My workspace", "nav.admin": "Admin panel", "nav.notifications": "Notifications", "nav.help": "Help", "nav.countries": "Country figures", "nav.events": "Events", "nav.assistant": "Research assistant",
  "auth.sign_in": "Sign in", "auth.sign_up": "Join free", "auth.sign_out": "Sign out", "auth.email": "Email", "auth.password": "Password",
  "act.search": "Search", "act.save": "Save", "act.saved": "Saved", "act.send": "Send", "act.cancel": "Cancel", "act.edit": "Edit", "act.delete": "Delete", "act.report": "Report a problem", "act.share": "Share", "act.more": "Show more", "act.back": "Back", "act.try_again": "Try again", "act.filter": "Filters", "act.clear": "Clear filters",
  "opp.closes": "Closes", "opp.source": "Open the original notice", "opp.check_first": "Always read the original notice before you act.", "opp.none": "Nothing matches yet. Try fewer filters.",
  "low.on": "Low-data mode is on", "low.label": "Low-data mode", "theme.label": "Colours", "theme.auto": "Same as my device", "theme.light": "Light", "theme.dark": "Dark", "lang.label": "Language", "lang.draft": "This translation is a draft. Some words may be wrong.", "home.search": "What are you looking for?", "home.new": "Never started a business? Begin here.",
} as const;
export type Key = keyof typeof en;
type Words = Partial<Record<Key, string>>;

const zu: Words = {
  "nav.opportunities": "Amathuba", "nav.companies": "Izinkampani", "nav.sectors": "Imikhakha", "nav.start": "Qala lapha", "nav.learn": "Funda", "nav.investment": "Abatshalizimali", "nav.funding": "Uxhaso", "nav.menu": "Imenyu", "nav.close": "Vala", "nav.home": "Ikhaya", "nav.messages": "Imiyalezo", "nav.saved": "Okugciniwe", "nav.account": "I-akhawunti", "nav.workspace": "Indawo yami yokusebenza", "nav.notifications": "Izaziso", "nav.help": "Usizo", "nav.events": "Imicimbi",
  "auth.sign_in": "Ngena", "auth.sign_up": "Joyina mahhala", "auth.sign_out": "Phuma", "auth.email": "I-imeyili", "auth.password": "Iphasiwedi",
  "act.search": "Sesha", "act.save": "Gcina", "act.saved": "Kugciniwe", "act.send": "Thumela", "act.cancel": "Khansela", "act.edit": "Hlela", "act.delete": "Susa", "act.report": "Bika inkinga", "act.share": "Yabelana", "act.more": "Bonisa okuningi", "act.back": "Emuva", "act.try_again": "Zama futhi", "act.filter": "Izihlungi", "act.clear": "Susa izihlungi",
  "opp.closes": "Kuvalwa", "opp.source": "Vula isaziso sokuqala", "opp.check_first": "Hlala ufunda isaziso sokuqala ngaphambi kokwenza okuthile.", "lang.label": "Ulimi", "home.search": "Ufunani?", "home.new": "Awukaze uqale ibhizinisi? Qala lapha.",
};
const xh: Words = {
  "nav.opportunities": "Amathuba", "nav.companies": "Iinkampani", "nav.sectors": "Amacandelo", "nav.start": "Qala apha", "nav.learn": "Funda", "nav.investment": "Abatyali-mali", "nav.funding": "Inkxaso-mali", "nav.menu": "Imenyu", "nav.close": "Vala", "nav.home": "Ikhaya", "nav.messages": "Imiyalezo", "nav.saved": "Okugciniweyo", "nav.account": "I-akhawunti", "nav.workspace": "Indawo yam yokusebenza", "nav.notifications": "Izaziso", "nav.help": "Uncedo", "nav.events": "Iminyhadala",
  "auth.sign_in": "Ngena", "auth.sign_up": "Joyina simahla", "auth.sign_out": "Phuma", "auth.email": "I-imeyile", "auth.password": "Iphaswedi",
  "act.search": "Khangela", "act.save": "Gcina", "act.saved": "Kugciniwe", "act.send": "Thumela", "act.cancel": "Rhoxisa", "act.edit": "Hlela", "act.delete": "Cima", "act.report": "Xela ingxaki", "act.share": "Yabelana", "act.more": "Bonisa okungakumbi", "act.back": "Emva", "act.try_again": "Zama kwakhona", "act.filter": "Izihluzi", "act.clear": "Susa izihluzi",
  "opp.closes": "Kuvalwa", "opp.source": "Vula isaziso sokuqala", "opp.check_first": "Soloko ufunda isaziso sokuqala phambi kokuba wenze nantoni na.", "lang.label": "Ulwimi", "home.search": "Ukhangela ntoni?", "home.new": "Awuzange uqale ishishini? Qala apha.",
};
const af: Words = {
  "nav.opportunities": "Geleenthede", "nav.companies": "Maatskappye", "nav.sectors": "Sektore", "nav.start": "Begin hier", "nav.learn": "Leer", "nav.investment": "Beleggers", "nav.funding": "Befondsing", "nav.menu": "Kieslys", "nav.close": "Sluit", "nav.home": "Tuis", "nav.messages": "Boodskappe", "nav.saved": "Gestoor", "nav.account": "Rekening", "nav.workspace": "My werkruimte", "nav.admin": "Administrasie", "nav.notifications": "Kennisgewings", "nav.help": "Hulp", "nav.countries": "Landsyfers", "nav.events": "Geleenthede en byeenkomste", "nav.assistant": "Navorsingsassistent",
  "auth.sign_in": "Meld aan", "auth.sign_up": "Sluit gratis aan", "auth.sign_out": "Meld af", "auth.email": "E-pos", "auth.password": "Wagwoord",
  "act.search": "Soek", "act.save": "Stoor", "act.saved": "Gestoor", "act.send": "Stuur", "act.cancel": "Kanselleer", "act.edit": "Wysig", "act.delete": "Verwyder", "act.report": "Rapporteer ’n probleem", "act.share": "Deel", "act.more": "Wys meer", "act.back": "Terug", "act.try_again": "Probeer weer", "act.filter": "Filters", "act.clear": "Maak filters skoon",
  "opp.closes": "Sluit", "opp.source": "Maak die oorspronklike kennisgewing oop", "opp.check_first": "Lees altyd die oorspronklike kennisgewing voordat jy optree.", "opp.none": "Niks pas nog nie. Probeer minder filters.", "low.on": "Lae-data-modus is aan", "low.label": "Lae-data-modus", "lang.label": "Taal", "lang.draft": "Hierdie vertaling is ’n konsep. Sommige woorde kan verkeerd wees.", "home.search": "Waarna soek jy?", "home.new": "Nog nooit ’n besigheid begin nie? Begin hier.",
};
const st: Words = {
  "nav.opportunities": "Menyetla", "nav.companies": "Dikhamphani", "nav.sectors": "Makala", "nav.start": "Qala mona", "nav.learn": "Ithute", "nav.investment": "Batsetedi", "nav.funding": "Ditjhelete tsa tshehetso", "nav.menu": "Menyu", "nav.close": "Kwala", "nav.home": "Lapeng", "nav.messages": "Melaetsa", "nav.saved": "Tse bolokilweng", "nav.account": "Akhaonto", "nav.notifications": "Ditsebiso", "nav.help": "Thuso", "nav.events": "Diketsahalo",
  "auth.sign_in": "Kena", "auth.sign_up": "Ikopanye mahala", "auth.sign_out": "Tswa", "auth.email": "Imeile", "auth.password": "Phasewete",
  "act.search": "Batla", "act.save": "Boloka", "act.saved": "E bolokilwe", "act.send": "Romela", "act.cancel": "Hlakola", "act.edit": "Fetola", "act.delete": "Tlosa", "act.report": "Tlaleha bothata", "act.share": "Arolelana", "act.more": "Bontsha tse ding", "act.back": "Morao", "act.try_again": "Leka hape", "act.filter": "Difilthara",
  "opp.closes": "E kwalwa", "opp.source": "Bula tsebiso ya pele", "lang.label": "Puo", "home.search": "O batla eng?", "home.new": "Ha o eso qale kgwebo? Qala mona.",
};
export const BUILT_IN: Record<string, Words> = { en, zu, xh, af, st };

/** Staff corrections win, then the built-in words, then English. */
export function translator(code: string, fixes: Record<string, string> = {}) {
  return (k: Key): string => fixes[k] ?? BUILT_IN[code]?.[k] ?? en[k];
}
export type T = ReturnType<typeof translator>;
