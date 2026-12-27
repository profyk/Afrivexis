# Design system

Afrivexis should feel like a busy, well-run market hall: warm, proud and African, and still clear and quick on a cheap phone.

| Token | Value | Use |
|---|---|---|
| Navy | `#06225a` | Main buttons, header, headings |
| Gold | `#e0a11b` | One main action on a page, the brand mark, the pattern |
| Text | Near black navy | Body text |
| Soft text | Grey blue | Dates and help. Still passes contrast |
| Line | Light blue grey | Separates rows |

The values live in `packages/ui/src/globals.css` and `apps/mobile/lib/theme.tsx`. Change both. The colour pairs for icons are in `packages/shared/src/looks.ts`, and a test keeps each pair readable.

## Light and dark

People choose light, dark or "same as my device" (the first setting): on the website with the button in the header or in the footer, in the app under Account.

- **Name colours by their job, never by their shade.** Use `bg-surface`, `text-head`, `border-edge` on the website and `C.surface`, `C.head`, `C.edge` from `useTheme()` in the app. A plain `bg-white` stays white in dark mode and hides its text.
- **Navy areas stay navy in both modes,** so white text on `navy` or `main` is always right. A heading or icon on the page uses `head` or `tick`, which turn light.
- The website keeps the choice in the cookie `theme`, so the server sends the right colours at once and nothing flashes. The app keeps it on the phone.
- The logo with the name is drawn for white. On dark, use the A alone (`brand/mark-dark.webp`) or put the full logo on a white plate. Printed pages are always light.

## Screen sizes

Plan for a laptop first, then a tablet, then a phone, and make every task possible on all three.

- **From 1024 pixels:** the area menu and the search filters stand at the side (`.finder`), and tables show in full.
- **From 768:** cards stand two or three in a row. The menu is behind a button.
- **Below that:** one column. A wide table scrolls inside its own box, never the whole page.
- Text keeps a comfortable line length at every size. Only cards, tables and forms use the extra width.
- **In the app,** `Grid` and `Pages cards` put cards side by side from 700 points. Pages of words stay in a narrow column.

## The weave

The pattern is our own drawing: split squares that mirror into diamonds, in the spirit of woven baskets and beadwork. It copies no community's symbols, so don't name it after one. Use it as a thin band where a navy area ends, never behind text. Two pages use it large, and always beside the words: the merchant portal's quilt and the admin panel's map.

- `brand/band.svg` (website) and `assets/band.png` (app): the band.
- `brand/africa.svg` and `assets/africa.png`: Africa filled with the weave, with the countries we have opened in bright gold. Today that is South Africa. **When a country opens, redraw the map and change the line under it.** The outline comes from Natural Earth, which is in the public domain.

## The two front doors

The merchant portal and the admin panel each open with their own picture, so nobody mistakes one for the other.

- **Merchant portal:** a bright quilt. Each kind of merchant has a patch between woven ones, and on the front page a patch opens an account of that kind. The colours are in `apps/portal/src/components/quilt.tsx`. Two patches that touch must not share a colour along their edge.
- **Admin panel:** Africa in the weave on navy, with South Africa in gold, and the form on a card. It has no link to join, because staff come by invitation.
- Both pictures move once when the page opens, and stay still for people who ask for less motion.
- Every password field is `Password` from `packages/ui/src/password.tsx`, with a button that says Show or Hide.
- While the backend is off, both pages can be seen and their form is switched off.

## One app, three ways to work

The phone app is one app. A person signs in once and changes account at the top of the first screen or under Account. `accountsOf` in `packages/shared/src/accounts.ts` decides which accounts someone has.

| Account | Bottom of the screen | The first screen answers | Its picture |
|---|---|---|---|
| Personal | Home, Learn, My work, Messages, Account | What can I do next? | Africa in the weave |
| Merchant | Today, Posts, Post, Messages, Account | Who waits for me? | The quilt |
| Investor | Today, Businesses, Contacts, My page, Account | Who wants to talk, and which businesses fit? | One large patch |

- What waits comes first, and what closes first is at its top. A request for notifications comes below it.
- An investor sees what fits, what does not, and which facts our team confirmed. Everything else is named as the owners' own words. We never rate an investment.
- `assets/quilt.png` and `assets/patch.png` are drawn from the same squares as `packages/ui/src/woven.tsx`.

## Signed-in areas and charts

- **One frame for all:** `Area` in `packages/ui/src/area.tsx` is the menu and page of the customer account, the merchant portal and the admin panel. The menu is fixed to the left edge, so only the page moves, and it stays in place while the pages inside it change: each app keeps it in a `layout.tsx`. The admin panel sets `desk` for a navy menu. Anything else in the window makes room for the menu with the class `beside`. A long menu keeps closed the groups nobody is working in, and shows how much waits in each.
- **The way out** stands at the foot of that menu and under the person's initials in the top bar, on every page. In the app it is on the first card under Account.
- **`Hero`** opens a home page, with up to four things people come to do. Use it on home pages only.
- **Charts** come from `packages/ui/src/charts.tsx`: `Stat` for one number, `Lines` for time, `Bars` for which is bigger. At most two lines, in the colours `keep` and `leave`, which were tested for colour blindness in both modes. Every chart also gives its numbers as words. Plot only what we counted.
- `e2e/looks.spec.ts` keeps pictures of the main pages with every run on GitHub, under **looks**. Look at them after a change to the design.

## Icons

Each kind of opportunity and each sector has one icon and colour, the same on the website and in the app. They are [Ionicons](https://ionic.io/ionicons) (MIT). The app has the whole set. The website has only those it uses, in `brand/icons.svg`: add a `<symbol>` there before you use a new name. The service worker keeps files in `brand/`, so raise the number in `public/sw.js` when you change one.

## Flags

`Flag`, `Nation` and `Nations` in `packages/ui/src/flag.tsx` draw a flag beside a country's name, never instead of it. The website uses pictures (`brand/flags`, from flag-icons, MIT licence), because Windows shows no flag emoji. The phone app uses emoji. `CountryPick` in `country.tsx` is the one way to choose a country on the web: it works with a keyboard and a screen reader, and is an ordinary list until the page is ready. Country names come from `countryName` in `packages/shared`.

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

Files are in `packages/ui/public/brand` and `apps/mobile/assets`. Keep clear space around it and don't recolour it. The app icon is the symbol alone, taken from the original icon, because the name was too small to read on a phone.

## Languages

Words for the interface are in `packages/shared/src/i18n.ts` and can be corrected in the admin panel. isiZulu, isiXhosa, Afrikaans and Sesotho are drafts and say so on screen.
