#!/usr/bin/env python3
"""Wake – das Sprachsystem: alle Texte, der Abgleich mit language.db und das Ausliefern.

In HTML steht {{t:NUMMER}}, im JavaScript t(NUMMER). Platzhalter wie {user}, {site}, {n}
füllt das JavaScript, {domain} der Server.

  python3 language.py           fehlende Texte in language.db ergänzen
  python3 language.py --check   prüfen, ob jede benutzte Nummer einen Text in jeder Sprache hat

Neuer Text: eine Zeile in TEXTS. Von Hand in language.db geänderte Texte bleiben erhalten.
Weitere Sprache:  ALTER TABLE texts ADD COLUMN fr TEXT;  und füllen. Lücken erscheinen auf Englisch.
"""
import glob
import json
import os
import re
import sqlite3
import sys

BASE = os.path.dirname(os.path.abspath(__file__))
PATH = os.path.join(BASE, "language.db")
LANGS = ("de", "en")  # Sprachen, die TEXTS mitbringt
DOMAIN = ""           # setzt wake.py beim Start

# Nummer: (Deutsch, Englisch)
TEXTS = {
    # --- allgemein
    1: ("Wake on {domain}", "Wake on {domain}"),
    2: ("Wake – Anmelden ohne Google & Co.", "Wake – sign in without the big platforms"),
    3: ("Rechtliches", "Legal"),
    4: ("Abmelden", "Log out"),
    5: ("Weiter", "Continue"),
    6: ("Zurück", "Back"),
    7: ("Speichern", "Save"),
    8: ("Abbrechen", "Cancel"),
    9: ("Löschen", "Delete"),
    10: ("Umbenennen", "Rename"),
    11: ("Name", "Name"),
    12: ("Fehler", "Error"),
    13: ("Laden …", "Loading …"),
    14: ("Kopieren", "Copy"),
    15: ("Kopiert!", "Copied!"),
    16: ("Drucken", "Print"),
    17: ("Schließen", "Close"),
    20: ("Wirklich löschen?", "Really delete?"),
    21: ("Angemeldet als {user}", "Signed in as {user}"),
    22: ("Neu anlegen", "Add new"),
    23: ("Neu generieren", "Generate new"),

    # --- Startseite & Anmeldung
    100: ("Willkommen bei Wake", "Welcome to Wake"),
    101: ("Gib deinen Nutzernamen ein. Gibt es ihn schon, meldest du dich an – sonst wird er neu angelegt.",
          "Enter your username. If it exists you sign in – otherwise it gets created."),
    102: ("Nutzername", "Username"),
    103: ("Los", "Go"),
    104: ("Anmeldung bei {site}", "Signing in to {site}"),
    105: ("Schritt {i} von {n}", "Step {i} of {n}"),
    106: ("Konto angelegt. Richte jetzt Anmeldeverfahren ein – bis dahin kommt jeder mit diesem Namen ohne Passwort hinein!",
          "Account created. Set up sign-in methods now – until then anyone using this name gets in without a password!"),
    107: ("Gib dein Passwort „{name}“ ein.", "Enter your password “{name}”."),
    108: ("Passwort", "Password"),
    110: ("Bestätige mit deinem Passkey „{name}“.", "Confirm with your passkey “{name}”."),
    111: ("Passkey verwenden", "Use passkey"),
    112: ("Stecke den USB-Stick „{name}“ ein und wähle ihn aus.", "Plug in the USB stick “{name}” and select it."),
    113: ("USB-Stick auswählen", "Select USB stick"),
    114: ("Halte den NFC-Tag „{name}“ an dein Gerät.", "Hold the NFC tag “{name}” to your device."),
    115: ("NFC scannen", "Scan NFC"),
    116: ("Scanne deinen PasQR „{name}“ mit der Kamera.", "Scan your PasQR “{name}” with the camera."),
    117: ("Scanne einen noch unbenutzten QR-Code aus deiner Liste.", "Scan an unused QR code from your list."),
    118: ("Gib einen deiner Einmalcodes ein.", "Enter one of your one-time codes."),
    119: ("Code", "Code"),
    120: ("Der Code liegt in deinem RSS-Feed „{name}“. Gib ihn hier ein.",
          "The code is in your RSS feed “{name}”. Enter it here."),
    121: ("Der Code wurde per Matrix gesendet. Gib ihn hier ein.", "The code was sent via Matrix. Enter it here."),
    122: ("Code erneut senden", "Send code again"),
    123: ("Gib den Code aus deiner Authenticator-App „{name}“ ein.",
          "Enter the code from your authenticator app “{name}”."),
    124: ("Kamera starten", "Start camera"),
    125: ("Oder Code von Hand eingeben", "Or enter the code by hand"),
    126: ("Kamera nicht verfügbar – gib den Code von Hand ein.", "Camera not available – enter the code by hand."),
    127: ("Angemeldet! Weiterleitung …", "Signed in! Redirecting …"),
    129: ("Bestätigen", "Confirm"),
    130: ("Dein Browser unterstützt WebUSB nicht (Chrome oder Edge).",
          "Your browser does not support WebUSB (Chrome or Edge)."),
    131: ("Dein Browser unterstützt Web NFC nicht (Chrome auf Android).",
          "Your browser does not support Web NFC (Chrome on Android)."),
    132: ("Dein Browser unterstützt keine Passkeys.", "Your browser does not support passkeys."),

    # --- Konten verwalten (account.html)
    200: ("Konten verwalten", "Manage accounts"),
    201: ("Hier stehen alle Webseiten, bei denen du dich mit Wake anmeldest. Klicke eine an, um ihren Anmeldeablauf festzulegen.",
          "These are all the websites where you sign in with Wake. Click one to set its sign-in sequence."),
    202: ("Warnung: Für „Wake“ ist noch kein Anmeldeverfahren festgelegt. Jeder, der deinen Nutzernamen eintippt, kommt ohne Passwort hinein. Lege jetzt einen Ablauf fest!",
          "Warning: no sign-in sequence is set for “Wake” yet. Anyone who types your username gets in without a password. Set one now!"),
    203: ("Anmeldeablauf (von oben nach unten)", "Sign-in sequence (top to bottom)"),
    204: ("Verfügbare Maßnahmen", "Available methods"),
    205: ("Ziehe Maßnahmen von rechts nach links oder nutze die Knöpfe. Beim Anmelden werden sie von oben nach unten durchlaufen.",
          "Drag methods from right to left or use the buttons. When signing in they run from top to bottom."),
    206: ("Leer: Ohne Maßnahmen kommt jeder ohne Passwort hinein!",
          "Empty: without methods anyone gets in without a password!"),
    207: ("Leer: Es gilt der Ablauf von „Wake“.", "Empty: the sequence of “Wake” applies."),
    208: ("Alle Maßnahmen sind schon im Ablauf.", "All methods are already in the sequence."),
    209: ("Noch keine Maßnahmen angelegt. Lege sie unter „Anmeldeoptionen verwalten“ an.",
          "No methods yet. Create them under “Manage sign-in options”."),
    210: ("Webseite entfernen", "Remove website"),
    211: ("Dein Konto auf diesem Server", "Your account on this server"),
    212: ("Nach oben", "Move up"),
    213: ("Nach unten", "Move down"),
    214: ("Aus Ablauf entfernen", "Remove from sequence"),
    215: ("Zum Ablauf hinzufügen", "Add to sequence"),
    216: ("Gespeichert", "Saved"),
    217: ("Diese Webseite wirklich entfernen? Sie muss sich beim nächsten Mal neu verbinden.",
          "Really remove this website? It has to reconnect next time."),

    # --- Anmeldeoptionen (auth.html)
    300: ("Anmeldeoptionen verwalten", "Manage sign-in options"),
    301: ("Lege hier Maßnahmen an. Von jeder Art sind bis zu {max} möglich, jede bekommt einen Namen.",
          "Create methods here. You can have up to {max} of each kind, each with its own name."),
    303: ("Noch nichts angelegt.", "Nothing created yet."),
    304: ("Name, z. B. „Passwort 1 von 5“", "Name, e.g. “Password 1 of 5”"),
    306: ("Nur jetzt sichtbar: Speichere oder drucke das jetzt. Es wird nur als Hash gespeichert und kann später nicht mehr angezeigt werden.",
          "Visible only now: save or print it. It is stored only as a hash and cannot be shown again."),
    308: ("{n} Codes übrig", "{n} codes left"),
    309: ("Passkey erstellen", "Create passkey"),
    320: ("Passwort", "Password"),
    321: ("Wird doppelt mit bcrypt gehasht gespeichert.", "Stored double-hashed with bcrypt."),
    322: ("Passkey", "Passkey"),
    323: ("Fingerabdruck, Gesicht, Gerätesperre oder Sicherheitsschlüssel (WebAuthn).",
          "Fingerprint, face, device lock or security key (WebAuthn)."),
    324: ("USB-Stick", "USB stick"),
    325: ("Die Geräte-ID wird doppelt gehasht gespeichert (WebUSB, nur Chrome oder Edge).",
          "The device ID is stored double-hashed (WebUSB, Chrome or Edge only)."),
    326: ("NFC", "NFC"),
    327: ("Die Tag-ID wird doppelt gehasht gespeichert (Web NFC, nur Chrome auf Android).",
          "The tag ID is stored double-hashed (Web NFC, Chrome on Android only)."),
    328: ("PasQR", "PasQR"),
    329: ("Ein QR-Code, den du beliebig oft scannen kannst.", "A QR code you can scan as often as you like."),
    330: ("QR-Codes (einmalig)", "QR codes (single use)"),
    331: ("Eine Liste von QR-Codes, jeder nur einmal nutzbar.", "A list of QR codes, each usable once."),
    332: ("Einmalcodes", "One-time codes"),
    333: ("Eine Liste von Codes, jeder nur einmal nutzbar.", "A list of codes, each usable once."),
    334: ("RSS", "RSS"),
    335: ("Den Einmalcode bekommst du in einem privaten RSS-Feed.", "You get the one-time code in a private RSS feed."),
    336: ("Authenticator-App", "Authenticator app"),
    337: ("TOTP: Ente Auth, Google Authenticator, Microsoft Authenticator und andere.",
          "TOTP: Ente Auth, Google Authenticator, Microsoft Authenticator and others."),
    338: ("Matrix", "Matrix"),
    339: ("Den Einmalcode bekommst du als Matrix-Nachricht (nur 1 Konto).",
          "You get the one-time code as a Matrix message (1 account only)."),
    340: ("Passwort (bleibt verborgen)", "Password (stays hidden)"),
    341: ("Passwort wiederholen", "Repeat password"),
    342: ("Gerät auswählen", "Select device"),
    343: ("Jetzt scannen", "Scan now"),
    344: ("Feed-Adresse", "Feed address"),
    345: ("Länge des Codes (4–64)", "Code length (4–64)"),
    346: ("Geheimer Schlüssel", "Secret key"),
    347: ("Code aus der App", "Code from the app"),
    348: ("Scanne den QR-Code in der App oder tippe den Schlüssel ein.",
          "Scan the QR code in the app or type in the key."),
    349: ("Matrix-ID, z. B. @name:server.org", "Matrix ID, e.g. @name:server.org"),
    350: ("Testcode senden", "Send test code"),
    351: ("Code aus der Matrix-Nachricht", "Code from the Matrix message"),
    352: ("Matrix ist auf diesem Server nicht eingerichtet.", "Matrix is not set up on this server."),
    353: ("PasQR erzeugen", "Create PasQR"),
    355: ("Passkey wird erstellt …", "Creating passkey …"),
    356: ("Verbunden mit {mxid}", "Connected to {mxid}"),
    357: ("Erkannt! Gib dem Gerät einen Namen und speichere.", "Detected! Give the device a name and save."),
    359: ("{n} von {max}", "{n} of {max}"),
    360: ("Löschen entfernt die Maßnahme auch aus allen Abläufen.",
          "Deleting also removes the method from all sequences."),

    # --- Rechtliches (gov.html)
    400: ("Rechtliches", "Legal"),
    401: ("Impressum", "Legal notice"),
    403: ("Betreiber dieser Instanz", "Operator of this instance"),
    404: ("Anschrift", "Address"),
    405: ("Kontakt", "Contact"),
    406: ("Datenschutz", "Privacy"),
    407: ("Wake speichert nur, was für die Anmeldung nötig ist: deinen Nutzernamen, die von dir angelegten Maßnahmen, die Liste deiner verbundenen Webseiten und deren Abläufe. Passwörter, Geräte-IDs und Codes liegen nur als Hash vor. TOTP-Geheimnisse und die Matrix-ID liegen im Klartext, sonst ließen sie sich nicht prüfen.",
          "Wake stores only what sign-in needs: your username, the methods you created, the list of connected websites and their sequences. Passwords, device IDs and codes are stored only as hashes. TOTP secrets and the Matrix ID are stored in plain text, otherwise they could not be checked."),
    408: ("Beim Anmelden wird ein Cookie gesetzt, das dich nur eingeloggt hält. Es gibt kein Tracking und keine Werbung.",
          "Signing in sets one cookie that only keeps you logged in. There is no tracking and no advertising."),
    409: ("Meldest du dich mit Wake bei einer anderen Webseite an, erfährt sie nur deinen Nutzernamen und den Namen dieses Servers.",
          "If you sign in to another website with Wake, it learns only your username and this server's name."),
    410: ("Für Matrix-Codes wird deine Matrix-ID an den vom Betreiber eingestellten Matrix-Server übermittelt.",
          "For Matrix codes your Matrix ID is sent to the Matrix server set up by the operator."),
    411: ("Rechtsgrundlagen, Speicherfristen und Betroffenenrechte muss der Betreiber ergänzen. Dies ist ein Platzhaltertext und keine Rechtsberatung.",
          "The operator must add legal bases, retention periods and data subject rights. This is placeholder text, not legal advice."),
    412: ("Hilfe und Support", "Help and support"),
    413: ("Passwort vergessen oder ausgesperrt? Schreibe dem Support per Matrix:",
          "Forgot your password or locked out? Write to support on Matrix:"),
    414: ("Matrix-Support", "Matrix support"),
    415: ("Zur Startseite", "Back to start"),

    # --- Fehlermeldungen
    500: ("Unbekannter Fehler.", "Unknown error."),
    501: ("Falsch. Versuche es noch einmal.", "Wrong. Try again."),
    502: ("Ungültiger Nutzername: 3–32 Zeichen, erlaubt sind Buchstaben, Zahlen sowie _ - .",
          "Invalid username: 3–32 characters, letters, digits and _ - . are allowed."),
    503: ("Der Ablauf ist abgelaufen. Beginne bitte neu.", "The sequence expired. Please start again."),
    504: ("Du bist nicht angemeldet.", "You are not signed in."),
    505: ("Dieses Konto gibt es auf diesem Server nicht. Lege es zuerst direkt hier an.",
          "This account does not exist on this server. Create it here first."),
    506: ("Ungültige Rücksprung-Adresse.", "Invalid return address."),
    507: ("Du hast schon die maximale Anzahl dieser Maßnahme ({max}).",
          "You already have the maximum number of this method ({max})."),
    508: ("Bitte gib einen Namen an.", "Please enter a name."),
    509: ("Nicht gefunden.", "Not found."),
    510: ("Matrix ist auf diesem Server nicht eingerichtet.", "Matrix is not set up on this server."),
    511: ("Die Matrix-Nachricht konnte nicht gesendet werden.", "The Matrix message could not be sent."),
    512: ("Ungültige Matrix-ID, Beispiel: @name:server.org", "Invalid Matrix ID, example: @name:server.org"),
    513: ("Passkey-Prüfung fehlgeschlagen.", "Passkey check failed."),
    514: ("Zu viele Fehlversuche. Beginne bitte neu.", "Too many failed attempts. Please start again."),
    515: ("Ungültige Eingabe.", "Invalid input."),
    516: ("Die Länge muss zwischen 4 und 64 liegen.", "The length must be between 4 and 64."),
    517: ("Bitte warte kurz, bevor du erneut sendest.", "Please wait a moment before sending again."),
    518: ("Die Passwörter stimmen nicht überein.", "The passwords do not match."),
    519: ("Die Anfrage kam von einer anderen Adresse und wurde abgelehnt.",
          "The request came from a different address and was rejected."),

    # --- Konto löschen
    600: ("Konto löschen", "Delete account"),
    601: ("Löscht dein Konto mit allen Maßnahmen, Abläufen und Webseiten unwiderruflich. Zur Bestätigung musst du das Wake-Anmeldeverfahren zweimal hintereinander durchlaufen.",
          "Permanently deletes your account with all methods, flows and sites. To confirm, you have to go through the Wake login procedure twice in a row."),
    602: ("Konto endgültig löschen", "Delete account permanently"),
    603: ("Willst du dein Konto wirklich unwiderruflich löschen? Alle Maßnahmen, Abläufe und Webseiten-Verknüpfungen werden entfernt. Das kann nicht rückgängig gemacht werden.",
          "Do you really want to permanently delete your account? All methods, flows and site links will be removed. This cannot be undone."),
    604: ("Durchgang {round} von {rounds} – Schritt {i} von {n}", "Round {round} of {rounds} – step {i} of {n}"),
    605: ("Abbrechen", "Cancel"),
    606: ("Löschen abgebrochen.", "Deletion cancelled."),
    607: ("Dein Konto wurde gelöscht.", "Your account has been deleted."),
    608: ("Dieser Benutzername ist nicht mehr verfügbar.", "This username is no longer available."),
    609: ("Hinweis: Codes aus Einmalcode-Listen und QR-Listen gelten nur einmal, für den zweiten Durchgang brauchst du einen neuen. Bei der Auth-App musst du auf den nächsten 6-stelligen Code warten (alle 30 Sekunden).",
          "Note: codes from one-time lists and QR lists work only once, so you need a new one for the second round. With an authenticator app, wait for the next 6-digit code (every 30 seconds)."),

    # --- Persönliche Daten & Freigaben
    700: ("Persönliche Daten", "Personal data"),
    701: ("Alles hier ist freiwillig. Webseiten sehen davon nichts, solange du es nicht für jede Webseite einzeln unter „Konten verwalten“ freigibst.",
          "Everything here is optional. Websites see none of it unless you allow it for each website separately under “Manage accounts”."),
    702: ("Vorname(n)", "First name(s)"),
    703: ("Nachname", "Last name"),
    704: ("E-Mail", "Email"),
    705: ("Telefonnummer", "Phone number"),
    706: ("Matrix-Account", "Matrix account"),
    707: ("Nur zum Weitergeben an Webseiten. Hat nichts mit dem Matrix-Konto für Bestätigungscodes zu tun und wird nicht geprüft.",
          "Only to pass on to websites. Unrelated to the Matrix account for confirmation codes and not verified."),
    708: ("Wohnort", "Residence"),
    709: ("Land", "Country"),
    710: ("Bundesstaat", "State / region"),
    711: ("PLZ", "Postal code"),
    712: ("Stadt", "City"),
    713: ("Persönliche Daten gespeichert.", "Personal data saved."),
    714: ("Speichern", "Save"),
    715: ("Von oben nach unten: Bundesstaat nur mit Land, PLZ und Stadt nur mit Bundesstaat.",
          "Top to bottom: a state needs a country, postal code and city need a state."),
    717: ("PLZ und Stadt", "Postal code and city"),
    720: ("Ungültige E-Mail-Adresse.", "Invalid email address."),
    721: ("Ungültige Telefonnummer.", "Invalid phone number."),
    723: ("Eingabe zu lang oder mit ungültigen Zeichen.", "Input too long or contains invalid characters."),
    724: ("Der Wohnort geht nur von oben nach unten: erst Land, dann Bundesstaat, dann PLZ und Stadt.",
          "Residence works top to bottom only: country first, then state, then postal code and city."),
    725: ("Ungültige Postleitzahl.", "Invalid postal code."),
    731: ("Was darf diese Webseite abrufen? Standardmäßig nichts.",
          "What may this website request? Nothing by default."),
    732: ("Noch keine Angaben gemacht.", "Nothing entered yet."),
    733: ("Persönliche Daten ausfüllen", "Fill in personal data"),
    734: ("Zugriff erlauben: {name}", "Allow access: {name}"),
    735: ("Erst die Stufe darüber freigeben (Land → Bundesstaat → PLZ und Stadt).",
          "Allow the level above first (country → state → postal code and city)."),
    740: ("Es gibt schon ein Matrix-Konto. Lösche es zuerst, wenn du ein anderes verwenden möchtest.",
          "A Matrix account already exists. Delete it first if you want to use a different one."),

    # --- Daten-API
    750: ("Ungültiges oder abgelaufenes Daten-Token.", "Invalid or expired data token."),

    # --- Captcha
    760: ("Ich bin kein Roboter", "I'm not a robot"),
    761: ("Nicht ganz richtig. Hier ist ein neues Bild.", "Not quite right. Here is a new image."),
    762: ("Wähle alle Felder, auf denen Kuromi zu sehen ist.", "Select every square that shows Kuromi."),
    763: ("Bestätigen", "Confirm"),
    764: ("Feld {n}", "Square {n}"),

    # --- Adresse & Kuromi-PasQR
    770: ("Straße", "Street"),
    771: ("Hausnummer", "House number"),
    772: ("Die Straße geht nur zusammen mit PLZ oder Stadt.", "A street needs a ZIP code or a city."),
    773: ("Die Hausnummer geht nur zusammen mit einer Straße.", "A house number needs a street."),
    774: ("Ein Kuromi-PasQR kann nicht umbenannt werden – lege stattdessen einen neuen an.",
          "A Kuromi PasQR cannot be renamed – create a new one instead."),

    # --- Registrierung aus, Geburtsdatum, Datenabrufe
    800: ("Kein Registrieren, nur anmelden", "No sign-up, sign-in only"),
    801: ("Geburtsdatum", "Date of birth"),
    802: ("Über 16", "Over 16"),
    803: ("Über 18", "Over 18"),
    804: ("Datenabrufe", "Data requests"),
    805: ("Konto auf anderem Server erstellen", "Create an account on another server"),
    806: ("übermittelt", "sent"),
    807: ("abgelehnt", "denied"),
    808: ("leer", "empty"),
    809: ("Noch keine Abrufe", "No requests yet"),
    810: ("Anmelden", "Sign in"),
    811: ("Importieren gesperrt", "Import locked"),
    812: ("Speichern", "Save"),

    # --- Export, Import, Glocke
    820: ("Konto exportieren", "Export account"),
    821: ("Neuer Name beim Import (optional)", "New name for import (optional)"),
    822: ("Konto importieren", "Import account"),
    823: ("Datei ungültig", "Invalid file"),
    824: ("Importiert – jetzt anmelden.", "Imported – you can sign in now."),
    825: ("Ausgelassene Passkeys: {n}", "Skipped passkeys: {n}"),
    826: ("Name ist vergeben oder gesperrt", "Name is taken or blocked"),
    827: ("Nur Passkeys im Ablauf – Konto wäre ungeschützt",
          "Only passkeys in the sequence – the account would be unprotected"),
    828: ("Neuere Version", "Newer version"),
    829: ("Ältere Version", "Older version"),
    830: ("Hier für RSS-Benachrichtigung klicken", "Click here for RSS notifications"),
    831: ("neu", "new"),

    # --- Namensprüfung auf der Startseite
    840: ("Konto erstellen", "Create account"),
    841: ("Nicht verfügbar", "Unavailable"),
    842: ("Konto existiert. Nicht deins? Wähle einen anderen Namen.", "Account exists. Not yours? Pick another name."),
    843: ("Name ist frei.", "Name is available."),
    844: ("Dieses Konto existiert nicht.", "This account does not exist."),
    845: ("Dieser Name ist gesperrt.", "This name is blocked."),
    846: ("3–32 Zeichen: A–Z, 0–9, _ . -", "3–32 characters: A–Z, 0–9, _ . -"),
    847: ("Zu viele Abfragen oder keine Verbindung. Gleich noch einmal.",
          "Too many requests or offline. Try again shortly."),

    # --- Support-Token
    9001: ("Nicht weiter? Diesen Schritt mit Support-Token überspringen", "Stuck? Skip this step with a support token"),
    9002: ("Support-Token (überspringt diesen Schritt)", "Support token (skips this step)"),
    9003: ("Mit Token anmelden", "Sign in with token"),
    9004: ("Token ungültig oder abgelaufen.", "Token invalid or expired."),
}

# Frühere Originaltexte: Steht in language.db noch genau dieser Wortlaut, wird er durch den aus TEXTS ersetzt.
OUTDATED = {
    9001: ("Passwort vergessen – mit Token fortfahren", "Forgot password – continue with token"),
    9002: ("Token vom Support", "Token from support"),
}


# ============================================================ Datenbank
def _columns(c):
    """Sprachspalten der Tabelle (nur einfache Namen, sie landen in SQL)."""
    return [r[1] for r in c.execute("PRAGMA table_info(texts)")
            if r[1] not in ("id", "note") and re.fullmatch(r"[a-z]{2,8}", r[1])]


def sync():
    """language.db anlegen bzw. ergänzen. Löscht nichts. Gibt die Zahl der geänderten Zeilen zurück."""
    c = sqlite3.connect(PATH)
    try:
        with c:  # alles oder nichts
            c.execute("CREATE TABLE IF NOT EXISTS texts(id INTEGER PRIMARY KEY, note TEXT, de TEXT, en TEXT)")
            have = {r[0]: (r[1], r[2]) for r in c.execute("SELECT id, de, en FROM texts")}
            changed = 0
            for i, new in TEXTS.items():
                old = have.get(i)
                if old is None:
                    c.execute("INSERT INTO texts(id, de, en) VALUES(?,?,?)", (i, *new))
                else:
                    want = new if old == OUTDATED.get(i) else tuple(o or n for o, n in zip(old, new))
                    if want == old:
                        continue
                    c.execute("UPDATE texts SET de=?, en=? WHERE id=?", (*want, i))
                changed += 1
    finally:
        c.close()
    return changed


# ============================================================ Ausliefern
_state = (None, {}, {})  # (Stand der Datei, Texte je Sprache, fertiges JavaScript je Sprache)


def _load():
    """Liest language.db nur neu, wenn sich die Datei geändert hat."""
    global _state
    stamp = (os.stat(PATH).st_mtime_ns, DOMAIN)
    if _state[0] != stamp:
        c = sqlite3.connect(PATH)
        try:
            langs = _columns(c)
            rows = c.execute(f"SELECT id, {', '.join(langs)} FROM texts").fetchall()
        finally:
            c.close()
        raw = {lang: {r[0]: r[n] for r in rows if r[n]} for n, lang in enumerate(langs, 1)}
        merged = {lang: {k: v.replace("{domain}", DOMAIN) for k, v in {**raw.get("en", {}), **own}.items()}
                  for lang, own in raw.items()}
        _state = (stamp, merged, {})
    return _state


def languages():
    return _load()[1].keys()


def texts(lang):
    """{Nummer: Text}, Lücken auf Englisch. Nur lesen, das Ergebnis wird zwischengespeichert."""
    data = _load()[1]
    return data.get(lang) or data.get("en", {})


def pick(query, cookie, accepted):
    """?lang= vor Cookie vor Browsersprache, sonst Englisch."""
    have = languages()
    for tag in (query, cookie, *(t.split("-")[0].lower() for t, _q in accepted)):
        if tag in have:
            return tag
    return "en"


def javascript(lang):
    _, data, cache = _load()
    if lang not in cache:
        cache[lang] = "window.T=%s;window.WAKE_DOMAIN=%s;" % (
            json.dumps(data.get(lang) or data.get("en", {}), ensure_ascii=False), json.dumps(DOMAIN))
    return cache[lang]


# ============================================================ Prüfung
def used_ids():
    """{Nummer: Dateien}, die im Code vorkommt."""
    used = {}
    patterns = (r"\{\{t:(\d+)\}\}", r"\bt\((\d+)\b", r"\b(?:bad|flow_err|ImportFail)\((\d{3})\b",
                r"\bbad\"\]\((\d{3})", r"\"error\":\s*(\d{3})", r"\bwarn\"\]\s*=\s*(\d{3})",
                r"\bT\.get\((\d{3})", r"\breturn\s+(?:None,\s*)?([57]\d\d)\b", r"\b(5\d\d),\s*\"fatal\"")
    for p in glob.glob(os.path.join(BASE, "**", "*.*"), recursive=True):
        name = os.path.relpath(p, BASE)
        if not p.endswith((".html", ".js", ".py")) or name.startswith("backups") or name.endswith(("jsQR.js", "language.py")):
            continue
        with open(p, encoding="utf-8") as f:
            s = f.read()
        found = [m for rx in patterns for m in re.findall(rx, s)]
        for block in re.findall(r"\bDATA_LABEL\s*=\s*\{([^}]*)\}", s):
            found += re.findall(r"\b\d{3}\b", block)
        for block in re.findall(r"\bTITLE\s*=\s*\{([^}]*)\}", s):
            found += [n for x in re.findall(r"\d{3}", block) for n in (x, int(x) + 1)]
        for n in found:
            used.setdefault(int(n), set()).add(name)
    return used


def check():
    used, data = used_ids(), _load()
    c = sqlite3.connect(PATH)
    try:
        langs = _columns(c)
        rows = {r[0]: r[1:] for r in c.execute(f"SELECT id, {', '.join(langs)} FROM texts")}
    finally:
        c.close()
    print(f"{len(used)} Nummern im Code benutzt, {len(rows)} in language.db, Sprachen: {', '.join(data[1])}")
    ok = True
    for i in sorted(used):
        gaps = [lang for n, lang in enumerate(langs) if i not in rows or not rows[i][n]]
        if gaps:
            print(f"FEHLT {i} ({', '.join(gaps)}) – benutzt in {', '.join(sorted(used[i]))}")
            ok = ok and not set(gaps) & set(LANGS)
    return ok


if __name__ == "__main__":
    print(f"language.db: {sync()} Texte ergänzt oder aktualisiert")
    if "--check" in sys.argv and not check():
        sys.exit(1)
