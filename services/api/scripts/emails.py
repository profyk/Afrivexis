"""Writes the sign-in emails that Supabase sends (supabase/templates) in the same frame as every other Afrivexis email.

    uv run python -m scripts.emails

Run it after changing app/mail.py or the words below. Copy the files into the online Supabase project afterwards, see docs/DEPLOYMENT.md.
"""
from pathlib import Path

from app import mail

FOLDER = Path(__file__).parents[3] / "supabase" / "templates"
SAFE = "Never give a code or password to anybody, including people who say they work for Afrivexis."


def link(kind: str) -> str:
    return "{{ .RedirectTo }}/auth/confirm?token_hash={{ .TokenHash }}&amp;type=" + kind


PAGES = {  # file -> (heading, text, button or code)
    "confirmation": ("Confirm your email", "Welcome to Afrivexis. Press the button to finish joining. It works once, for one hour.", mail.button(link("email"), "Confirm my email") + '<p style="margin:0">If the page asks for a code, type this one:</p>' + mail.code("{{ .Token }}")),
    "recovery": ("Choose a new password", "Someone asked to reset the password for this email. If it was you, press the button. If not, ignore this message and nothing changes.", mail.button(link("recovery"), "Choose a new password")),
    "email_change": ("Confirm the change of email", "Press the button to confirm this change. If you did not ask for it, sign in and change your password now.", mail.button(link("email_change"), "Confirm the change")),
    "magic_link": ("Confirm it is you", "You asked for a code to confirm it is you on Afrivexis. It works for one hour. If you did not ask, ignore this email.", mail.code("{{ .Token }}")),  # for people who joined with Google or Apple and have no password
    "reauthentication": ("Your security code", "Type this code on the page that asked for it.", mail.code("{{ .Token }}")),
}


def pages() -> dict[str, str]:
    foot = f'<strong style="color:{mail.NAVY}">{mail.DEFAULT["footer"]}</strong><br>{SAFE}'
    return {name: mail.frame(title, f'<p style="margin:0 0 14px">{text}</p>{action}', foot, site="{{ .SiteURL }}") for name, (title, text, action) in PAGES.items()}


if __name__ == "__main__":
    for name, html in pages().items():
        (FOLDER / f"{name}.html").write_text(html)
        print(f"supabase/templates/{name}.html")
