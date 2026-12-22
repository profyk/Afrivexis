# Design system

Afrivexis should feel like a busy, well-run market hall: warm, proud and African, and still clear and quick on a cheap phone.

| Token | Value | Use |
|---|---|---|
| Navy | `#06225a` | Main buttons, header, headings |
| Gold | `#e0a11b` | One main action on a page, the brand mark, the pattern |
| Text | Near black navy | Body text |
| Soft text | Grey blue | Dates and help. Still passes contrast |
| Line | Light blue grey | Separates rows |

The values live in `apps/web/src/app/globals.css` and `apps/mobile/lib/ui.tsx`. Change both. The colour pairs for icons are in `packages/shared/src/looks.ts`, and a test keeps each pair readable.

## The weave

The pattern is our own drawing: split squares that mirror into diamonds, in the spirit of woven baskets and beadwork. It copies no community's symbols, so don't name it after one. Use it as a thin band where a navy area ends, never behind text.

- `brand/band.svg` (website) and `assets/band.png` (app): the band.
- `brand/africa.svg` and `assets/africa.png`: Africa filled with the weave, with the countries we have opened in bright gold. Today that is South Africa. **When a country opens, redraw the map and change the line under it.** The outline comes from Natural Earth, which is in the public domain.

## Icons

Each kind of opportunity and each sector has one icon and colour, the same on the website and in the app. They are [Ionicons](https://ionic.io/ionicons) (MIT). The app has the whole set. The website has only those it uses, in `brand/icons.svg`: add a `<symbol>` there before you use a new name. The service worker keeps files in `brand/`, so raise the number in `public/sw.js` when you change one.

## Rules

- **Cards for things people choose between:** opportunities, companies, plans, next steps. **Rows for everything else:** settings, records and admin lists.
- **Next steps repeat facts.** The cards on Home come from the person's own records (`nextSteps` in `looks.ts`). Never write one that guesses.
- **Real people only.** No stock faces, made-up stories or invented numbers. Add photos when we have real ones with written permission.
- **One gold button** on a page.
- **Colour never carries meaning alone.** Every label has words.
- **Say it plainly.** Short sentences, common words, the reader as "you".
- **Buttons say what happens:** "Send quotation", not "Submit".
- **Every screen has four states:** loading, empty with a next step, error with a way to try again, and content.
- **Touch areas** are at least 44 pixels high.
- **Dates** show the day, and a closing time shows the time zone when it matters.
- **Unverified, sponsored and official** labels keep the same words and colours everywhere.

## Low data

System fonts, few pictures, small pages. The map, icons and band together are about 11 KB. Low-data mode leaves out the map and turns the band into a gold line. The app keeps lessons and lists that were already opened.

## Logo

Files are in `apps/web/public/brand` and `apps/mobile/assets`. Keep clear space around it and don't recolour it. The app icon is the symbol alone, taken from the original icon, because the name was too small to read on a phone.

## Languages

Words for the interface are in `packages/shared/src/i18n.ts` and can be corrected in the admin panel. isiZulu, isiXhosa, Afrikaans and Sesotho are drafts and say so on screen.
