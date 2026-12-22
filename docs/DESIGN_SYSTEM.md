# Design system

Afrivexis should feel like a well-run public library: calm, clear and quick on a cheap phone.

| Token | Value | Use |
|---|---|---|
| Navy | `#06225a` | Main buttons, header, headings |
| Gold | `#e0a11b` | One main action on a page, the brand mark |
| Text | Near black navy | Body text |
| Soft text | Grey blue | Dates and help. Still passes contrast |
| Line | Light blue grey | Separates rows |

The values live in `apps/web/src/app/globals.css` and `apps/mobile/lib/ui.tsx`. Change both.

## Rules

- **Rows before boxes.** Lists use lines, not cards.
- **One gold button** on a page.
- **Colour never carries meaning alone.** Every label has words.
- **Say it plainly.** Short sentences, common words, the reader as "you".
- **Buttons say what happens:** "Send quotation", not "Submit".
- **Every screen has four states:** loading, empty with a next step, error with a way to try again, and content.
- **Touch areas** are at least 44 pixels high.
- **Dates** show the day, and a closing time shows the time zone when it matters.
- **Unverified, sponsored and official** labels keep the same words and colours everywhere.

## Low data

System fonts, few pictures, small pages. Low-data mode leaves out pictures. The app keeps lessons and lists that were already opened.

## Logo

Files are in `apps/web/public/brand` and `apps/mobile/assets`. Keep clear space around it and don't recolour it. The app icon still contains the word "Afrivexis", which is hard to read at small sizes. A version with the symbol alone would work better.

## Languages

Words for the interface are in `packages/shared/src/i18n.ts` and can be corrected in the admin panel. isiZulu, isiXhosa, Afrikaans and Sesotho are drafts and say so on screen.
