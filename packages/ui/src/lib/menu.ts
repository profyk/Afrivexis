import type { Row, T } from "@afrivexis/shared";
import type { Item } from "../header";

/** What a signed-in member finds in the menu of the website and the merchant portal. */
export const memberMenu = (me: Row | null, f: Row, t: T): Item[] => !me ? [] : [["/account", t("nav.home")], ...(me.staff ? [["/admin", t("nav.admin")] as Item] : []),
  ...me.organisations.map((o: Row): Item => [`/orgs/${o.id}`, o.name]), ["/orgs/new", "Open a merchant account"], ["/account/saved", t("nav.saved")],
    ...(f.messaging ? [["/messages", t("nav.messages")] as Item] : []), ["/account/notifications", `${t("nav.notifications")}${me.unread ? ` (${me.unread})` : ""}`], ["/account/profile", t("nav.account")]];
