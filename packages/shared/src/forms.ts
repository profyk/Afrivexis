import { GOAL, HOW_FAR, NEED_KIND, NEED_OFTEN, NEED_UNIT, SEEN_BY, EXTRACTIVE_HANDOVER, EXTRACTIVE_OFFERS, EXTRACTIVE_WORK, VOLUME, HANDOVER, HARVEST, PRODUCE, QUALITY, UNIT, CARRIED_BY, CARRY_BY, travels, HOW_OFTEN, LOAD, JOB_KIND, MEDIA_STAGE, WORK_KIND, WORK_STAGE, abroad, CATEGORY, COMPANY_TYPE, CONDITION, CURRENCIES, DELIVERY_TERMS, GROUPS, INSTITUTION, ORG_KIND, OWNERSHIP, PAPER, PAY, RESULT, STAGE, STORY, TOPIC, TYPES, INVESTOR, opts, type Option } from "./labels";
import type { Row } from "./api";

/** One description of a form, drawn by the website and the phone app. */
export type Field = {
  name: string; label: string; help?: string; required?: boolean; max?: number;
  kind?: "text" | "long" | "email" | "url" | "tel" | "number" | "money" | "date" | "moment" | "select" | "choice" | "many" | "check" | "password" | "list" | "country" | "region" | "sector" | "sectors" | "countries" | "rows";
  /** A country list that also holds the countries sellers from abroad may come from. */
  world?: boolean;
  /** A country list with every country in Africa, also those where Afrivexis is not open yet. */
  africa?: boolean;
  /** Every country in Africa, and those sellers from abroad may come from. */
  anywhere?: boolean;
  /** Leaves out countries that staff closed for new members. */
  joining?: boolean;
  options?: Option[]; optionsFor?: (v: Row) => Option[]; of?: Field[]; addLabel?: string; when?: (v: Row) => boolean; placeholder?: string; group?: string;
};
const s = (name: string, label: string, options: Record<string, string>, extra: Partial<Field> = {}): Field => ({ name, label, kind: "select", options: opts(options), ...extra });
const m = (name: string, label: string, options: Record<string, string>, extra: Partial<Field> = {}): Field => ({ name, label, kind: "many", options: opts(options), ...extra });
const currency: Field = { name: "currency", label: "Currency", kind: "select", options: CURRENCIES };

export const organisationForm: Field[] = [
  { name: "name", label: "Name", required: true, help: "The name customers know. For yourself, use your own name or a trade name. People see it on what you post." },
  { name: "country_code", label: "Country", kind: "country", world: true, joining: true, required: true, help: "Where the business is registered or works. Every country in Africa is here." },
  { name: "region_id", label: "Province or region", kind: "region" }, { name: "city", label: "City or town", max: 200, help: "Customers see it on your page. Never give your home address." },
  s("kind", "Who is it for?", ORG_KIND, { required: true, when: (v) => !abroad(v.country_code), help: "You do not need to be registered to start." }),
  s("institution_type", "Type of institution", INSTITUTION, { required: true, when: (v) => v.kind === "institution" && !abroad(v.country_code) }),
  m("company_types", "Categories", COMPANY_TYPE, { required: true, when: (v) => v.kind !== "institution" || abroad(v.country_code), help: "Choose all that fit. You can change them later." }),
  { name: "official_url", label: "Official website", kind: "url", required: true, help: "We use it to confirm who you are.", when: (v) => v.kind === "institution" || abroad(v.country_code) },
  { name: "registration_number", label: "Company registration number", required: true, when: (v) => abroad(v.country_code), help: "From your country’s company register. We check it. It stays private unless you choose to show it." },
  { name: "registration_number", label: "Registration number", when: (v) => !["individual", "informal"].includes(v.kind) && !abroad(v.country_code), help: "Private unless you choose to show it." },
  { name: "supplies", label: "We sell products or services", kind: "check", when: (v) => !abroad(v.country_code) }, { name: "buys", label: "We buy from suppliers", kind: "check", when: (v) => !abroad(v.country_code) },
];
export const opportunityForm: Field[] = [
  s("category", "What are you sharing?", CATEGORY, { required: true, group: "The notice" }),
  { name: "type", label: "Type", kind: "select", required: true, optionsFor: (v) => opts(TYPES[v.category] ?? {}), when: (v) => !!v.category },
  { name: "title", label: "Title", required: true, max: 200, help: "Say what is needed, in plain words." },
  { name: "description", label: "Description", kind: "long" }, { name: "buyer_name", label: "Organisation offering it", required: true },
  { name: "country_code", label: "Country", kind: "country", required: true }, { name: "region_id", label: "Province or region", kind: "region" }, { name: "location", label: "Place" },
  s("procurement_class", "Goods, works or services", { goods: "Goods", works: "Works", services: "Services" }, { when: (v) => v.category === "procurement" }),
  s("pay", "Pay", PAY, { required: true, when: (v) => v.category === "work" }), { name: "pay_note", label: "Pay details", when: (v) => v.category === "work" },
  s("stage", "Stage of the project", STAGE, { required: true, when: (v) => v.category === "community_project" }),
  { name: "published_on", label: "Published on", kind: "date", group: "Dates and value" }, { name: "closes_at", label: "Closes at", kind: "moment", help: "Your local time." },
  { name: "value_min", label: "Lowest value", kind: "money" }, { name: "value_max", label: "Highest value", kind: "money" }, currency,
  { name: "eligibility", label: "Who can apply", kind: "long", group: "Who and how" }, m("for_groups", "Set aside for", GROUPS), { name: "sectors", label: "Sectors", kind: "sectors" },
  { name: "requirements", label: "What applicants need", kind: "rows", addLabel: "Add a requirement", of: [s("kind", "Kind", { registration: "Registration", certification: "Certificate", experience: "Experience", turnover: "Turnover", capacity: "Capacity", document: "Document", location: "Location", other: "Other" }, { required: true }), { name: "description", label: "Requirement", required: true }, { name: "mandatory", label: "Compulsory", kind: "check" }] },
  { name: "submission_method", label: "How to apply" }, { name: "submission_instructions", label: "Instructions", kind: "long" }, { name: "contact_details", label: "Published contact details", help: "Only details meant for the public." },
  { name: "source_url", label: "Link to the original notice", kind: "url", required: true, group: "Source" }, { name: "source_reference", label: "Reference number" },
  { name: "documents", label: "Documents", kind: "rows", addLabel: "Add a document", of: [{ name: "title", label: "Name", required: true }, { name: "url", label: "Link", kind: "url", required: true }] },
];
export const companyForm: Field[] = [
  { name: "tagline", label: "One clear line", max: 160, placeholder: "We make school desks and deliver across Limpopo", group: "About" }, { name: "description", label: "What you do", kind: "long" },
  { name: "sectors", label: "Sectors", kind: "sectors", help: "More questions for your sector appear after you save." }, m("company_types", "Type of company", COMPANY_TYPE),
  { name: "city", label: "City or town", group: "Where you work" }, { name: "region_id", label: "Province or region", kind: "region" }, { name: "operating_countries", label: "Countries you work in", kind: "countries" }, { name: "export_markets", label: "Countries you export to", kind: "countries" }, { name: "languages", label: "Languages you speak", kind: "list" },
  { name: "capacity", label: "How much you can supply", group: "Capacity" }, { name: "minimum_order", label: "Smallest order" }, { name: "export_experience", label: "Export experience", kind: "long" },
  s("size_range", "Number of people", { "1": "1", "2-9": "2 to 9", "10-49": "10 to 49", "50-249": "50 to 249", "250+": "250 or more" }), { name: "founded_year", label: "Year started", kind: "number" },
  { name: "website", label: "Website", kind: "url", group: "Contact" }, { name: "public_email", label: "Business email", kind: "email" }, { name: "public_phone", label: "Business phone", kind: "tel" }, { name: "address", label: "Address", kind: "long" },
  m("ownership_labels", "Ownership, if you want to say", OWNERSHIP),
];
export const SHOWABLE = { website: "Website", public_email: "Email", public_phone: "Phone", address: "Address", registration_number: "Registration number", size_range: "Number of people", ownership_labels: "Ownership" };
export const offeringForm: Field[] = [s("kind", "Kind", { product: "Product", service: "Service", capability: "Capability" }, { required: true }), { name: "name", label: "Name", required: true }, { name: "category", label: "Category" }, { name: "description", label: "Description", kind: "long" },
  { name: "sector_id", label: "Sector", kind: "sector", when: (v) => v.kind === "product" }, s("condition", "Condition", CONDITION, { when: (v) => v.kind === "product" }), { name: "price_from", label: "Price from", kind: "money" }, { ...currency, when: (v) => !!v.price_from }, { name: "price_unit", label: "Price for", placeholder: "each, tonne, box of 12", when: (v) => !!v.price_from },
  { name: "minimum_order", label: "Smallest order", when: (v) => v.kind === "product" }, { name: "delivers_to", label: "Countries you deliver to", kind: "countries", when: (v) => v.kind === "product", help: "Your own country is always included. Buyers in these countries find you." }, { name: "delivers_to", label: "Countries you serve", kind: "countries", when: (v) => v.kind !== "product", help: "Your own country is always included." }, { name: "lead_time_days", label: "Days until you can deliver", kind: "number", when: (v) => v.kind === "product" },
  { name: "made_in", label: "Made in", kind: "country", anywhere: true, when: (v) => v.kind === "product", help: "Buyers in other African countries may pay less customs duty when it is made in Africa." }, { name: "hs_code", label: "HS code", placeholder: "843780", when: (v) => v.kind === "product", help: "The customs number of the product, 6 to 10 digits. Customs or your shipping agent can tell you." }, m("origin_proof", "Proof of origin you can give", { SADC: "SADC certificate of origin", AfCFTA: "AfCFTA certificate of origin" }, { when: (v) => v.kind === "product" && !!v.made_in, help: "Tick only what you can really get. See African trade rules for how." }), { name: "is_public", label: "Show on our page and in the product search", kind: "check" }];
/** A product from a seller outside Africa. Buyers cannot visit, so it says more, and a person at Afrivexis looks at it first. */
export const importForm: Field[] = [
  { name: "name", label: "Product or machine", required: true, group: "The product", help: "Say what it is, with its size or model." }, { name: "sector_id", label: "Sector", kind: "sector", required: true }, { name: "category", label: "Kind of product", placeholder: "Maize mill" },
  { name: "description", label: "What it does, and what comes with it", kind: "long", required: true, help: "Power supply, size, output and standards. Buyers compare these." }, s("condition", "Condition", CONDITION, { required: true, help: "Many African countries limit or forbid used goods." }), { name: "made_in", label: "Made in", kind: "country", world: true, required: true },
  { name: "price_from", label: "Price from", kind: "money", group: "Price and delivery" }, { ...currency, when: (v) => !!v.price_from, required: true }, { name: "price_unit", label: "Price for", placeholder: "each", when: (v) => !!v.price_from }, { name: "minimum_order", label: "Smallest order" }, { name: "lead_time_days", label: "Days from order to dispatch", kind: "number" },
  { name: "delivers_to", label: "African countries you deliver to", kind: "countries", required: true }, s("delivery_terms", "What the price covers", DELIVERY_TERMS, { required: true, help: "The international delivery terms, Incoterms 2020." }), { name: "hs_code", label: "HS code", help: "Six to ten digits. Buyers need it to look up the import duty." },
  { name: "warranty", label: "Warranty", group: "After the sale" }, { name: "after_sales", label: "Spare parts, installation and repairs in Africa", kind: "long", help: "Say honestly when there is no local support." },
  { name: "lawful", label: "This product is real, ours to sell and legal to export", kind: "check", help: "Never weapons, drugs, copies of a brand, hazardous waste, wildlife, or goods under sanctions." }, { name: "is_public", label: "Show it to buyers once it is approved", kind: "check" }];
/** A route, or a service at one place such as a warehouse. Which papers it needs depends on the kind of work, the countries and dangerous goods. */
const goes = (v: Row) => travels(v.mode), far = (v: Row) => v.mode === "air" || v.mode === "sea", near = (v: Row) => v.mode === "road" || v.mode === "rail", stays = (v: Row) => !!v.mode && !goes(v), serves = (v: Row) => ["forwarding", "clearing"].includes(v.mode);
const { people, ...FREIGHT } = LOAD;
const ends = (name: string, label: string): Field[] => [{ name, label, kind: "country", africa: true, required: true, when: near }, { name, label, kind: "country", anywhere: true, required: true, when: far }];
export const transportForm: Field[] = [
  s("mode", "Kind of service", CARRY_BY, { required: true, group: "The service" }), { name: "title", label: "Title", required: true, max: 200, placeholder: "Refrigerated loads, Durban to Johannesburg" },
  { name: "description", label: "What you offer", kind: "long", required: true, help: "What is included, how long it takes, and what a client should prepare." },
  { name: "from_place", label: "From", required: true, group: "The route", placeholder: "Durban", when: goes }, ...ends("from_country", "Country it starts in"), { name: "to_place", label: "To", required: true, placeholder: "Johannesburg", when: goes }, ...ends("to_country", "Country it ends in"),
  { name: "through", label: "Other countries on the way", kind: "countries", when: near, help: "Crossing a border needs a permit, also when you only pass through." }, { name: "through", label: "Other countries where you stop", kind: "countries", anywhere: true, when: far },
  s("frequency", "How often", HOW_OFTEN, { required: true, when: goes }), { name: "both_ways", label: "We also take loads back", kind: "check", when: goes },
  { name: "from_place", label: "Where you work", required: true, group: "The place", placeholder: "Durban harbour", when: stays, help: "One town, port or airport. Add a service for each place." }, { name: "through", label: "Other countries you serve", kind: "countries", anywhere: true, when: serves },
  m("goods", "What you carry", FREIGHT, { required: true, group: "The load", when: (v) => near(v) || v.mode === "sea" }), m("goods", "What you carry", LOAD, { required: true, group: "The load", when: (v) => v.mode === "air", help: "People travel by charter only. Single tickets are not sold here." }), m("goods", "What you store", FREIGHT, { required: true, group: "The goods", when: (v) => v.mode === "storage" }), m("goods", "What you handle", FREIGHT, { group: "The goods", when: (v) => stays(v) && !["storage", "repair"].includes(v.mode) }),
  { name: "dangerous_goods", label: "We take dangerous goods, such as fuel, gas or chemicals", kind: "check", when: (v) => goes(v) || v.mode === "storage", help: "This needs an extra paper." }, { name: "vehicles", label: "Your equipment", placeholder: "Eight refrigerated trailers, two aircraft or 4,000 m² of space" }, { name: "max_load_tonnes", label: "Heaviest load, in tonnes", kind: "number", when: (v) => v.mode !== "repair" && v.mode !== "clearing" },
  s("carried_by", "Who does the work?", CARRIED_BY, { required: true, help: "Clients see this. When you hire partners, you answer for their papers too." }), { name: "tracking", label: "Clients can follow the load", kind: "check", when: (v) => goes(v) || v.mode === "forwarding" }, { name: "insured", label: "We insure the goods", kind: "check", when: (v) => v.mode !== "repair", help: "Clients see this as stated by you, and may ask for the policy." },
  { name: "price_from", label: "Price from", kind: "money", group: "Price" }, { ...currency, when: (v) => !!v.price_from, required: true }, { name: "price_unit", label: "Price for", placeholder: "load, tonne, container, flight hour", when: (v) => !!v.price_from },
  { name: "promise", label: "We follow the rules for transport companies", kind: "check", group: "Our promise", help: "Vehicles, aircraft, ships and buildings are safe. Workers keep to their hours and rest. They get at least the pay and conditions in the agreement that covers them, and are free to join a union or not. We take nothing that our papers do not allow. We never ask for money to release goods from customs without an official document." }, { name: "is_public", label: "Show it once our papers are confirmed", kind: "check" }];
/** One harvest or one group of animals. Short, because many farmers fill it in on a phone in the field. */
export const produceForm: Field[] = [
  s("kind", "What do you sell?", PRODUCE, { required: true, group: "What you have" }), { name: "name", label: "Name", required: true, max: 200, placeholder: "Spinach", help: "What buyers call it. Add the variety or breed if you know it." },
  { name: "quantity", label: "How much", kind: "number", required: true, help: "What a buyer can get each time." }, s("unit", "Counted in", Object.fromEntries(Object.entries(UNIT).map(([k, [, many]]) => [k, many])), { required: true }), s("how_often", "How often", HARVEST, { required: true }),
  s("quality", "Class", QUALITY, { when: (v) => ["vegetables", "fruit", "grain", "nuts", "eggs"].includes(v.kind), help: "Leave it open when you are not sure." }), { name: "pack", label: "How it is packed", max: 200, placeholder: "10 kg pockets" }, { name: "description", label: "Anything else buyers should know", kind: "long", max: 5000 },
  { name: "available_from", label: "Ready from", kind: "date", required: true, group: "When and where" }, { name: "available_until", label: "Last day", kind: "date", required: true, help: "It leaves the search by itself after this day." },
  { name: "town", label: "Nearest town", required: true, max: 200, placeholder: "Tzaneen", help: "Never the address of your farm. You share that with a buyer you trust." }, { name: "region_id", label: "Province", kind: "region" }, s("handover", "Who moves it?", { collect: "The buyer collects", deliver: "We deliver", both: "Both are possible" }, { required: true }),
  { name: "cold_store", label: "We keep it cold", kind: "check" }, { name: "several_farms", label: "We sell together with other farms", kind: "check", help: "Together you can fill a larger order." }, { name: "exports_to", label: "African countries you can send it to", kind: "countries", help: "Leave this open when you sell only in your own country." },
  { name: "price_from", label: "Price from", kind: "money", group: "Price", help: "Leave it open and buyers ask you." }, { ...currency, when: (v) => !!v.price_from, required: true }, { name: "price_unit", label: "Price for", placeholder: "bunch, kg, animal", when: (v) => !!v.price_from },
  { name: "claim_proof", label: "Proof for words such as organic or free range", max: 200, group: "Our promise", help: "Only when you use such words. Name the system and your number, because the law asks for it." },
  { name: "healthy", label: "The animals are healthy and free to move", kind: "check", when: (v) => v.kind === "livestock", help: "No animal is limping or has blisters, and no quarantine or movement stop holds for the farm. We ask you again every month." },
  { name: "promise", label: "This is ours to sell, and we follow the rules for farmers", kind: "check", help: "We grew or raised it, or sell it for farmers who agreed. We keep to the waiting days after spraying or medicine, and give the buyer the papers the law asks for." }, { name: "is_public", label: "Show it to buyers", kind: "check" }];
/** What a mining, oil or gas company offers. The first answer decides the other questions and the legal papers. */
const sells = (v: Row) => ["own_minerals", "traded_minerals", "fuel_bulk", "lpg"].includes(v.activity);
export const extractivesForm: Field[] = [
  s("activity", "What do you do?", EXTRACTIVE_WORK, { required: true, group: "Your work", help: "Add one advert for each kind of work. Each kind needs its own legal papers." }),
  { name: "offers", label: "What exactly?", kind: "many", required: true, optionsFor: (v) => opts(EXTRACTIVE_OFFERS[v.activity] ?? {}), when: (v) => Object.keys(EXTRACTIVE_OFFERS[v.activity] ?? {}).length > 1 },
  { name: "title", label: "Title", required: true, max: 200, placeholder: "Washed coal for boilers, Mpumalanga" }, { name: "description", label: "Describe it", kind: "long", required: true, help: "What a buyer gets, how you work and what they should prepare. Never offer gold, platinum, rough diamonds, explosives, mining rights or fuel “allocations”." },
  { name: "place", label: "Town or mine", required: true, group: "Where", help: "Where the goods are loaded, or where your team starts from.", placeholder: "Emalahleni" }, { name: "region_id", label: "Province", kind: "region" },
  { name: "grade", label: "Quality", max: 200, group: "Quality and amount", placeholder: "Chrome 42%, moisture 6%", when: sells, help: "The numbers on your latest test report." }, { name: "tested_by", label: "Who tested it, and when", max: 200, placeholder: "Name of the laboratory, November 2026", when: sells },
  { name: "monthly_volume", label: "Most you can supply in a month", kind: "number", when: sells }, s("volume_unit", "Unit", VOLUME, { when: (v) => sells(v) && !!v.monthly_volume, required: true }), { name: "minimum_order", label: "Smallest order", max: 200, when: sells, placeholder: "One truck, 34 tonnes" },
  s("delivery", "How does the buyer get it?", EXTRACTIVE_HANDOVER, { when: sells, required: true, help: "A truck with fuel or gas needs papers for dangerous goods." }),
  { name: "price_from", label: "Price from", kind: "money", group: "Price", help: "You may leave this out, because many prices change every month." }, { ...currency, when: (v) => !!v.price_from, required: true }, { name: "price_unit", label: "Price for", placeholder: "tonne, litre, day", when: (v) => !!v.price_from },
  { name: "promise", label: "We follow the rules for this work", kind: "check", group: "Our promise", help: "We offer only what our licence covers, and we can show where it comes from. Our people are trained and safe. We never ask for money to “release” an order, and we tell Afrivexis when a licence changes or ends." }, { name: "is_public", label: "Show it once it is checked", kind: "check" }];
export const certificationForm: Field[] = [{ name: "name", label: "Certificate", required: true }, { name: "issuer", label: "Issued by" }, { name: "number", label: "Number", help: "Never shown to the public." }, { name: "valid_until", label: "Valid until", kind: "date" }, { name: "is_public", label: "Show on our page", kind: "check" }];
export const referenceForm: Field[] = [{ name: "project", label: "Project", required: true }, { name: "client_name", label: "Client" }, { name: "year", label: "Year", kind: "number" }, { name: "description", label: "What you did", kind: "long" }, { name: "client_permission", label: "The client agreed to be named", kind: "check" }, { name: "is_public", label: "Show on our page", kind: "check" }];
export const paperForm: Field[] = [s("kind", "Kind", PAPER, { required: true }), { name: "name", label: "Name", required: true }, { name: "reference", label: "Reference", help: "Do not add a PIN or password." }, { name: "issued_on", label: "Issued on", kind: "date" }, { name: "valid_until", label: "Valid until", kind: "date", help: "We remind you before this date." }];
export const rfqForm: Field[] = [
  { name: "title", label: "What do you need?", required: true }, { name: "description", label: "Details", kind: "long", required: true },
  { name: "items", label: "Items", kind: "rows", required: true, addLabel: "Add an item", of: [{ name: "description", label: "Item", required: true }, { name: "quantity", label: "Quantity", kind: "number", required: true }, { name: "unit", label: "Unit", placeholder: "each" }] },
  { name: "sectors", label: "Sectors", kind: "sectors" }, { name: "country_code", label: "Country", kind: "country", required: true }, { ...currency, required: true },
  s("delivery", "Delivery", { supplier_delivers: "The supplier delivers", buyer_collects: "We collect", separate_transport: "We need a separate transport company" }, { required: true }),
  { name: "collect_from", label: "Collect from", when: (v) => v.delivery !== "supplier_delivers" }, { name: "delivery_location", label: "Deliver to" }, { name: "delivery_terms", label: "Delivery terms" }, { name: "quality_requirements", label: "Quality needed", kind: "long" },
  { name: "closes_at", label: "Quotations close at", kind: "moment", required: true }, s("visibility", "Who can see it", { invited: "Only companies we invite", public: "Any company on Afrivexis" }, { required: true }),
  { name: "international", label: "Checked sellers outside Africa may quote too", kind: "check", help: "Leave this empty to ask African suppliers only. From abroad, count shipping, customs duty and VAT on top." },
];
/** One thing a business needs. The match worker compares the title, so it names the thing itself. */
export const needForm: Field[] = [
  s("kind", "What do you need?", NEED_KIND, { required: true, group: "What you need" }), { name: "title", label: "Name it", required: true, max: 200, placeholder: "Fertiliser for maize", help: "Start with the thing itself. Add the details below." },
  { name: "details", label: "Details", kind: "long", max: 3000, help: "Quality, size, packing or certificates. Leave out phone numbers and addresses." }, { name: "sector_id", label: "Industry it belongs to", kind: "sector" },
  { name: "amount", label: "How much", kind: "number" }, s("unit", "Counted in", Object.fromEntries(Object.entries(NEED_UNIT).map(([k, [, many]]) => [k, many])), { required: true, when: (v) => !!v.amount }), s("how_often", "How often", NEED_OFTEN, { required: true }),
  { name: "from_country", label: "Country where the load starts", kind: "country", required: true, group: "Where and when", when: (v) => v.kind === "transport" }, { name: "country_code", label: "Country where you need it", kind: "country", required: true, group: "Where and when" }, { name: "place", label: "City or town", max: 200 }, { name: "needed_by", label: "Needed by", kind: "date" },
  s("look", "How far may we look?", HOW_FAR, { required: true, when: (v) => v.kind !== "transport", help: "Sellers outside Africa are shown only when nobody in Africa fits well. Shipping, customs duty and VAT then come on top of the price." }),
  { name: "budget", label: "Budget for all of it", kind: "money", group: "Private", help: "Only your team sees it. We use it to compare prices." }, { ...currency, when: (v) => !!v.budget, required: true }, s("visibility", "Who may see this need?", SEEN_BY, { required: true, help: "Businesses that fit see your name, country and this need. They never see your budget or contact details." }),
];
/** The facts of one project. What it needs is a list of its own, see supply.ts. */
export const projectForm: Field[] = [
  { name: "project", label: "Name of the project", required: true, max: 120, placeholder: "Road from Kano to Zaria, part 2", help: "Only your team sees this name." }, { name: "country_code", label: "Country of the site", kind: "country", required: true },
  { name: "place", label: "Nearest city or town", max: 200, help: "Companies in this town come first." }, { name: "needed_by", label: "First delivery by", kind: "date" },
  s("look", "How far may we look?", HOW_FAR, { required: true, help: "Sellers outside Africa are shown only when nobody in Africa fits well." }),
];
export const goalForm: Field[] = [
  m("goals", "What do you want to achieve?", GOAL), { name: "countries", label: "In which countries?", kind: "countries", help: "Leave this open for all of Africa." }, { name: "note", label: "In your own words", kind: "long", max: 500 },
];
export const resultForm: Field[] = [
  s("kind", "What happened?", RESULT, { required: true }), { name: "title", label: "Short title", required: true }, { name: "happened_on", label: "Date", kind: "date", required: true },
  { name: "amount", label: "Amount", kind: "money", when: (v) => !["jobs_created", "job_found", "business_registered"].includes(v.kind) }, { ...currency, when: (v) => !["jobs_created", "job_found", "business_registered"].includes(v.kind) },
  { name: "people", label: "How many jobs", kind: "number", required: true, when: (v) => v.kind === "jobs_created" }, s("jobs_kind", "Kind of jobs", { permanent: "Permanent", temporary: "Temporary" }, { when: (v) => v.kind === "jobs_created" }),
  s("helped", "Did Afrivexis help?", { yes: "Yes", partly: "Partly", no: "No" }, { required: true }), { name: "note", label: "Notes", kind: "long" },
  { name: "count_publicly", label: "Count this in public totals", kind: "check", help: "Your name is never shown, and small groups stay hidden." },
];
export const profileForm: Field[] = [
  { name: "display_name", label: "Your name", required: true }, { name: "headline", label: "One line about you" }, { name: "bio", label: "About you", kind: "long" }, { name: "country_code", label: "Country", kind: "country" }, { name: "region_id", label: "Province or region", kind: "region" },
  m("labels", "I am", { entrepreneur: "Entrepreneur", youth_entrepreneur: "Young entrepreneur", student: "Student", professional: "Professional", job_seeker: "Looking for work", artisan: "Artisan", informal_business: "Informal business", sme: "Small business owner", farmer: "Farmer", exporter: "Exporter", investor: "Investor", mentor: "Mentor", researcher: "Researcher", ngo: "NGO worker", government: "Government official" }),
  { name: "sectors", label: "Sectors I care about", kind: "sectors" }, { name: "languages", label: "Languages", kind: "list" }, { name: "is_public", label: "Let other members find me", kind: "check" },
];
export const storyForm: Field[] = [
  s("kind", "What is it?", STORY, { required: true, help: "A tutorial teaches. News tells people what happened, with a link to where it comes from. A business update is about you." }), s("topic", "Topic", TOPIC, { required: true }),
  { name: "title", label: "Title", required: true, max: 200 }, { name: "summary", label: "Summary", kind: "long", required: true, max: 400, help: "One or two sentences. People read this first." },
  { name: "body", label: "Text", kind: "long", help: "Start a heading with ## and each point of a list with a dash. You can leave this empty when a video says it all." },
  { name: "source_url", label: "Where does the news come from?", kind: "url", required: true, when: (v) => v.kind === "news", help: "A link that people can check." },
  { name: "minutes", label: "Minutes it takes", kind: "number", when: (v) => v.kind === "tutorial" },
  { name: "promotes", label: "This promotes something we sell", kind: "check", when: (v) => v.kind === "update", help: "It then carries the label “Advertisement”." },
];
/** What people say about a picture or video before they add it. */
/** A site, or work under way or done. `job` is set when it shows a job that was followed here. */
export const showcaseForm = (job?: boolean): Field[] => [
  { name: "title", label: "Title", required: true, max: 200, help: "For example: Access road for a clinic, 4 km." }, s("kind", "What is it?", WORK_KIND, { required: true }), s("stage", "What do the pictures show?", WORK_STAGE, { required: true }),
  { name: "summary", label: "Describe it", kind: "long", required: true, max: 3000, help: "What you built, made or delivered, how big it is and what was special about it." },
  { name: "country_code", label: "Country", kind: "country", required: true }, { name: "place", label: "Place", help: "A town or area is enough." },
  { name: "started_on", label: "Started", kind: "date" }, { name: "finished_on", label: "Finished", kind: "date", required: true, when: (v) => v.stage === "completed" },
  { name: "client_name", label: "Client", help: job ? "Only when the client agreed to be named." : "Leave this empty unless the client agreed in writing to be named." }, { name: "client_agreed", label: "The client agreed to be named", kind: "check", when: (v) => !!v.client_name },
];
export const stageField: Field = s("stage", "When was it taken?", MEDIA_STAGE, { required: true });
export const jobForm: Field[] = [
  s("side", "What happened?", { contractor: "We won this work", client: "We gave this work to a business" }, { required: true }), { name: "title", label: "What is the job?", required: true, max: 200 }, s("kind", "Kind of work", JOB_KIND, { required: true }),
  { name: "client_name", label: "Who is the client?", required: true, when: (v) => v.side === "contractor" && !v.other_org, help: "The name on the contract or the award. If the client is on Afrivexis, find it below instead." },
  { name: "place", label: "Where is the work?" }, { name: "description", label: "What was agreed?", kind: "long", help: "Both sides read this. Leave out private details." },
  { name: "value", label: "Contract value", kind: "money", help: "Only the two sides see it. Our team does not." }, { ...currency, required: true, when: (v) => !!v.value },
];
export const mediaForm: Field[] = [
  { name: "about", label: "What does it show?", required: true, max: 300, help: "This text is read aloud to people who cannot see it." },
  { name: "rights", label: "I may use this, and the people in it agree", kind: "check", help: "Leave out children, and anything that belongs to somebody else." },
];
export const campaignForm: Field[] = [
  { name: "title", label: "Title", required: true }, { name: "summary", label: "Summary", kind: "long", required: true }, s("topic", "Topic", TOPIC, { required: true }), { name: "audience", label: "Who it is for" }, { name: "country_code", label: "Country", kind: "country", required: true }, { name: "starts_on", label: "Starts", kind: "date", required: true }, { name: "ends_on", label: "Ends", kind: "date", required: true },
  { name: "parts", label: "Lessons, videos and events", kind: "rows", addLabel: "Add a part", of: [s("kind", "Kind", { lesson: "Lesson", video: "Video link", event: "Event" }, { required: true }), { name: "title", label: "Title", required: true }, { name: "body", label: "Text", kind: "long", help: "Teach only. Keep products for the offer box." }, { name: "url", label: "Link", kind: "url" }, { name: "starts_at", label: "Event time", kind: "moment" }, { name: "minutes", label: "Minutes", kind: "number" }] },
  { name: "offer_text", label: "Product offer, shown apart from the lessons", kind: "long", group: "Offer, if any" }, { name: "offer_url", label: "Offer link", kind: "url" }, { name: "licence_details", label: "Licence details of the provider" },
];
export const INSTRUMENT = { equity: "Shares in the business", loan: "Loan", grant: "Grant", revenue_share: "Share of revenue", trade_finance: "Trade finance", partnership: "Partnership" };
export const SUPPORT = { ...INSTRUMENT, training: "Training", workspace: "Workspace", mentoring: "Mentoring" };
export const BUSINESS_STAGE = { idea: "Idea", started: "Just started", trading: "Trading", growing: "Growing", established: "Established" };
export const investorForm: Field[] = [
  { name: "name", label: "Public name", required: true, group: "Your page" }, { name: "about", label: "About you", kind: "long", required: true }, m("instruments", "What you offer", SUPPORT), m("stages", "Stages you back", BUSINESS_STAGE), { name: "country_codes", label: "Countries", kind: "countries" }, { name: "sector_ids", label: "Sectors", kind: "sectors" },
  { name: "amount_min", label: "Smallest amount", kind: "money" }, { name: "amount_max", label: "Largest amount", kind: "money" }, currency, { name: "offers", label: "More about what you offer", kind: "long" }, { name: "how_to_apply", label: "How to apply", kind: "long" }, { name: "apply_url", label: "Application link", kind: "url" }, { name: "next_intake", label: "Next intake", kind: "date" },
  { name: "open_to_coinvest", label: "Open to investing with others", kind: "check" }, s("audience", "Who can see it", { members: "Signed-in members", public: "Everyone" }, { required: true }),
];
export const investorKind = s("kind", "What are you?", INVESTOR, { required: true });
export const caseForm: Field[] = [
  { name: "title", label: "What you want to do", required: true, group: "Your case" }, { name: "summary", label: "Your business in a few lines", kind: "long", required: true }, { name: "use_of_funds", label: "What the money will pay for", kind: "long", required: true }, { name: "progress", label: "Progress so far", kind: "long" }, { name: "team", label: "The team", kind: "long" }, { name: "risks", label: "What could go wrong", kind: "long", required: true, help: "Honest risks build trust." },
  m("instruments", "What you are looking for", INSTRUMENT, { required: true }), s("stage", "Stage", BUSINESS_STAGE, { required: true }), { name: "amount_min", label: "Amount needed", kind: "money", required: true }, { name: "amount_max", label: "Up to", kind: "money" }, currency, { name: "figures_private", label: "Show figures only after we accept a contact", kind: "check" },
];

export const ORG_ROLE = { owner: "Owner: full control", admin: "Administrator: runs the workspace and team", procurement: "Procurement: asks for and compares quotations", sales: "Sales: company page and quotations", finance: "Finance: plan and sent quotations", programme_manager: "Programme manager: programmes, campaigns and events", readonly: "Read-only" };
export const EVENT_KIND = { webinar: "Webinar", workshop: "Workshop", roundtable: "Roundtable", trade_event: "Trade event", trade_mission: "Trade mission", matchmaking: "Matchmaking", meeting: "Meeting" };
export const eventForm: Field[] = [
  { name: "title", label: "Title", required: true }, s("kind", "Kind", EVENT_KIND, { required: true }), { name: "description", label: "What happens", kind: "long", required: true },
  { name: "starts_at", label: "Starts", kind: "moment", required: true }, { name: "ends_at", label: "Ends", kind: "moment", required: true }, { name: "country_code", label: "Country", kind: "country" }, { name: "location", label: "Place", help: "Leave empty for an online event." },
  { name: "join_url", label: "Online link", kind: "url", help: "Only people who registered see it." }, { name: "capacity", label: "Number of places", kind: "number" }, { name: "sponsor_name", label: "Sponsor, if any" },
];
export const programmeForm: Field[] = [
  { name: "name", label: "Name", required: true }, { name: "description", label: "What it offers and who it is for", kind: "long", required: true }, { name: "sponsor_name", label: "Paid for by" }, s("status", "Status", { draft: "Draft", active: "Active", completed: "Completed", cancelled: "Cancelled" }, { required: true }),
  { name: "starts_on", label: "Starts", kind: "date" }, { name: "ends_on", label: "Ends", kind: "date" }, { name: "is_public", label: "Show this programme to everyone", kind: "check" },
];

/** Keeps the fields a form owns, turns blanks into nulls and numbers into numbers. */
export function clean(fields: Field[], v: Row): Row {
  const out: Row = {};
  for (const f of fields) {
    if (f.when && !f.when(v)) continue;
    let x = v[f.name];
    if (f.kind === "check") x = !!x;
    else if (["many", "sectors", "countries"].includes(f.kind ?? "")) x = x ?? [];
    else if (f.kind === "list") x = Array.isArray(x) ? x : String(x ?? "").split(",").map((i) => i.trim()).filter(Boolean);
    else if (f.kind === "rows") x = (x ?? []).map((r: Row) => clean(f.of!, r));
    else if (typeof x === "string" && !x.trim()) x = null;
    else if (["number", "money"].includes(f.kind ?? "") && x !== null && x !== undefined) x = Number(x);
    else if (typeof x === "string") x = x.trim();
    if (x === undefined) x = null;
    out[f.name] = x;
  }
  return out;
}
/** Missing required answers, so people hear about them before anything is sent. */
export function missing(fields: Field[], v: Row): Record<string, string> {
  const out: Record<string, string> = {};
  for (const f of fields) {
    if (f.when && !f.when(v)) continue;
    const x = v[f.name];
    if (f.required && (x === null || x === undefined || x === "" || (Array.isArray(x) && !x.length))) out[f.name] = `Please fill in “${f.label}”.`;
    if (f.kind === "rows") (x ?? []).forEach((r: Row, i: number) => Object.entries(missing(f.of!, r)).forEach(([k, t]) => { out[`${f.name}.${i}.${k}`] = t; }));
  }
  return out;
}
