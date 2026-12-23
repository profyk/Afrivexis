"""How our emails look and read. Staff change the wording and the colour in the admin panel; the frame stays the same so people recognise a real Afrivexis email."""
from __future__ import annotations

import hashlib
import re
import secrets
from html import escape
from typing import Any

from .config import settings
from .db import Db

DEFAULT = {"sender_name": "Afrivexis", "support_name": "Afrivexis Support", "reply_to": "", "footer": "Connecting Africa to Opportunity.", "accent": "#e0a11b"}

NAVY = "#0b2a5b"


async def brand(db: Db) -> dict[str, Any]:
    async with db.system():
        return DEFAULT | (await db.val("select value from system_settings where key = 'email_brand'") or {})


def fill(text: str, words: dict[str, Any]) -> str:
    return re.sub(r"\{(\w+)\}", lambda m: str(words.get(m[1], "")), text)


def web(path: str | None) -> str | None:
    return f"{settings().web_url}{path}" if path and path.startswith("/") else path


def admin(path: str) -> str:
    return f"{(settings().admin_url or settings().web_url).rstrip('/')}{path}"


async def send_template(db: Db, key: str, to: str, words: dict[str, Any], *, link: str | None = None, user_id: Any = None, stream: str = "notice", invoice_id: Any = None, **extra: Any) -> None:
    async with db.system():
        t = await db.one("select * from email_templates where key = %(k)s", k=key)
        assert t
        body = re.sub(r"\n{3,}", "\n\n", fill(t["body"], words)).strip()
        # A subject is one line, whatever a person typed into their name.
        await db.insert("email_outbox", user_id=user_id, to_email=to, category="account", subject=" ".join(fill(t["subject"], words).split())[:200], body_text=body, link=web(link), button=t["button"], template=key, stream=stream, invoice_id=invoice_id, **extra)


def key_hash(key: str) -> str:
    return hashlib.sha256(key.encode()).hexdigest()


async def ticket_link(db: Db, t: dict[str, Any]) -> str:
    """A member signs in to read the answer. A visitor has no account, so their link carries a key after the #, which browsers never send to a server."""
    if t["user_id"]:
        return f"/support/{t['id']}"
    key = secrets.token_urlsafe(32)
    async with db.system():
        await db.run("update support_tickets set guest_keys = (array_append(guest_keys, %(h)s))[greatest(cardinality(guest_keys) - 8, 1):] where id = %(t)s", h=key_hash(key), t=t["id"])
    return f"/support/{t['id']}#key={key}"


def sender(row: dict[str, Any], b: dict[str, Any]) -> str:
    address = settings().email_from.split("<")[-1].rstrip("> ").strip()
    name = f"{row['from_name'][:60]} through {b['sender_name']}" if row.get("from_name") else b["support_name"] if row.get("stream") == "support" else b["sender_name"]
    return f"{re.sub(r'[^\w .&-]', '', name) or 'Afrivexis'} <{address}>"


def footer(row: dict[str, Any], b: dict[str, Any]) -> tuple[str, str, str]:
    """The last lines: our motto, why the person got this, and a link."""
    if row.get("stream") == "support":
        return b["footer"], "You get this because you wrote to our support team. To answer, open the conversation.", ""
    if row.get("stream") == "billing":
        return b["footer"], "You get this because it is about a payment on your account. We never ask for your password, PIN or six-digit code.", ""
    if row.get("stream") == "client":
        return b["footer"], f"{row.get('from_name') or 'A business'} sent you this with Afrivexis. You pay them, not us, and we don’t hold the money. If you don’t know them or it looks wrong, tell us.", f"{settings().web_url}/support"
    if row.get("stream") == "security" or row.get("template") == "staff_invitation":
        return b["footer"], "We send this kind of message to keep accounts safe, so it can’t be switched off.", ""
    return b["footer"], "Choose which emails you get", f"{settings().web_url}/account/notifications"


def plain(row: dict[str, Any], b: dict[str, Any]) -> str:
    end = [x for x in footer(row, b) if x]
    return row["body_text"] + (f"\n\n{row['link']}" if row["link"] else "") + "\n\n--\n" + "\n".join(end)


def button(link: str, text: str) -> str:
    """`link` must be escaped already."""
    return (f'<table role="presentation" cellpadding="0" cellspacing="0" style="margin:26px 0"><tr><td style="background:{NAVY};border-radius:8px"><a href="{link}" style="display:inline-block;padding:13px 24px;color:#ffffff;font-weight:700;text-decoration:none">{escape(text)}</a></td></tr></table>')


def code(value: str) -> str:
    """A code in large letters, easy to read out and to copy."""
    return f'<p style="margin:22px 0;padding:18px;background:#f3f5f9;border-radius:8px;text-align:center;font-size:34px;font-weight:700;letter-spacing:8px;color:{NAVY}">{value}</p>'


def frame(title: str, inner: str, foot: str, *, name: str = "Afrivexis", accent: str = DEFAULT["accent"], site: str | None = None) -> str:
    """The one frame of every Afrivexis email, also of the sign-in emails that Supabase sends (see scripts/emails.py). Tables and inline styles, because many mail programs ignore anything newer. The name stands beside the picture, so the email is ours also when pictures are blocked."""
    return (f'''<!doctype html>
<html lang="en">
<head><meta charset="utf-8"><meta name="viewport" content="width=device-width"><meta name="color-scheme" content="light"><title>{title}</title></head>
<body style="margin:0;background:#f3f5f9">
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="background:#f3f5f9"><tr><td align="center" style="padding:28px 12px">
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="max-width:580px;background:#ffffff;border-radius:12px;overflow:hidden;font-family:Arial,Helvetica,sans-serif;color:#14213a;font-size:16px;line-height:1.55">
<tr><td style="background:{NAVY};padding:18px 28px;border-bottom:4px solid {accent}"><img src="{site or escape(settings().web_url)}/brand/email-mark.png" width="40" height="40" alt="" style="vertical-align:middle;border:0"><span style="color:#ffffff;font-size:21px;font-weight:700;vertical-align:middle;padding-left:12px">{name}</span></td></tr>
<tr><td style="padding:30px 28px 12px"><h1 style="font-size:22px;line-height:1.3;margin:0 0 18px;color:{NAVY}">{title}</h1>{inner}</td></tr>
<tr><td style="padding:16px 28px 26px;border-top:1px solid #e3e8f0;font-size:13px;color:#5b6780">{foot}</td></tr>
</table></td></tr></table>
</body>
</html>
''')


def render(row: dict[str, Any], b: dict[str, Any]) -> str:
    """Every piece of text is escaped, because members' own words can be in it."""
    paras = "".join(f'<p style="margin:0 0 14px">{escape(p).replace(chr(10), "<br>")}</p>' for p in re.split(r"\n\s*\n", row["body_text"]) if p.strip())
    motto, why, link = footer(row, b)
    last = f'<a href="{escape(link)}" style="color:#5b6780">{escape(why)}</a>' if link else escape(why)
    return frame(escape(row["subject"]), paras + (button(escape(row["link"]), row.get("button") or "Open Afrivexis") if row["link"] else ""), f'<strong style="color:{NAVY}">{escape(motto)}</strong><br>{last}',
                 name=escape(b["support_name"] if row.get("stream") == "support" else b["sender_name"]), accent=b["accent"] if re.fullmatch(r"#[0-9a-fA-F]{6}", b["accent"]) else DEFAULT["accent"])
