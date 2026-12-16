#!/usr/bin/env python3
"""Gmail OTP: shows one-time codes received in Gmail in a small popup; "Copier" copies the code.

Works on Windows, macOS and Linux with only the Python standard library (tkinter included).
First run: asks for the application key, opens the Google consent page, then installs itself
to start with the computer. Run it again any time: it does not start twice.
"""

import base64
import email
import email.utils
import getpass
import hashlib
import hmac
import html
import http.server
import json
import os
import platform
import queue
import re
import secrets
import shutil
import socket
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import webbrowser
from email.header import decode_header, make_header
from pathlib import Path

try:
    import certifi
    import ssl
    SSL_CONTEXT = ssl.create_default_context(cafile=certifi.where())
except ImportError:
    SSL_CONTEXT = None

try:
    import tkinter as tk
    from tkinter import messagebox
    from tkinter import simpledialog
except ImportError:  # Linux without python3-tk
    tk = None

APP_NAME = "Gmail OTP"
HOME_DIR = Path.home() / ".gmail-otp"
KEY_PATH = HOME_DIR / "app_key.json"
TOKEN_PATH = HOME_DIR / "token.json"
LOG_PATH = HOME_DIR / "log.txt"
INSTALLED_SCRIPT = HOME_DIR / "gmail_otp.py"
INSTANCE_TOKEN_PATH = HOME_DIR / "instance.token"  # secret the running copy requires before it quits
FROZEN = getattr(sys, "frozen", False)  # built into a single program with PyInstaller

AUTH_URI = "https://accounts.google.com/o/oauth2/auth"
TOKEN_URI = "https://oauth2.googleapis.com/token"
GMAIL_API = "https://gmail.googleapis.com/gmail/v1/users/me"
GMAIL_SCOPE = "https://www.googleapis.com/auth/gmail.readonly"

POLL_SECONDS = 1
POPUP_SECONDS = 120
CLIPBOARD_CLEAR_SECONDS = 60
MAX_MESSAGE_AGE_SECONDS = 15 * 60
SINGLE_INSTANCE_PORT = 47913

# Application key encrypted with a password shared privately (see encrypt_app_key). Empty: the key itself is asked.
EMBEDDED_KEY = "XZ5YyTO8R1sk5+DpI/4doEwe2kjc0J5TqYdwwxv+8aC8eNE2EdiPCX2pDO0en1sGqcPnbkuqYl2L4tRCx06Fe8X7QB96uOkiATBPnh1kXnA10xZtLb+NWedYkJogpQ5I4DCoMr5TcvNBp/dIb+7HRDQc8phqkfEP+MlwCEArCFvDnHPgXVbiXjkBHhlhF+vwB6t3g21QBoD/VdKfzogz0P0SbV+fgivdhGG1/lRWtrXsrTs="
SCRYPT_N = 2 ** 17

# French and English wording of one-time-code mails.
KEYWORDS = re.compile(
    r"code|otp|\bpin\b|token|passcode|2fa|mfa|"
    r"verif|vérif|authenti|confirm|valid|"
    r"one[- ]time|single[- ]use|security|log ?in|sign[- ]?in|two[- ]factor|two[- ]step|"
    r"usage unique|mot de passe temporaire|sécurité|securite|connexion|connecter|identifi|"
    r"double authentification|deux étapes|activation",
    re.IGNORECASE,
)
# Codes: G-123456, 123 456 / 123-456, 4-8 digits, or 6-8 uppercase letters and digits.
CODE_PATTERNS = [
    re.compile(r"\b[A-Z]{1,3}-\d{4,8}\b"),
    re.compile(r"(?<![\d/.,:€$-])\d{2,4}(?:[ -]\d{2,4}){1,3}(?![\d%€$]|[/.,:-]\d)"),
    re.compile(r"(?<![\d/.,:€$#-])\d{4,8}(?![\d%€$]|[/.,:-]\d)"),
    re.compile(r"\b(?=[A-Z0-9]*\d)(?=[A-Z0-9]*[A-Z])[A-Z0-9]{6,8}\b"),
]
YEAR = re.compile(r"^(19|20)\d\d$")


def log(message):
    line = time.strftime("%Y-%m-%d %H:%M:%S ") + message
    print(line, flush=True)
    try:
        with LOG_PATH.open("a", encoding="utf-8") as file:
            file.write(line + "\n")
    except OSError:
        pass


# --- Code detection ---------------------------------------------------------------------------

def decoded(value):
    try:
        return str(make_header(decode_header(value or "")))
    except Exception:
        return value or ""


def message_text(message):
    parts = []
    for part in message.walk():
        content_type = part.get_content_type()
        if content_type not in ("text/plain", "text/html") or part.get_filename():
            continue

        payload = part.get_payload(decode=True) or b""
        text = payload.decode(part.get_content_charset() or "utf-8", errors="replace")
        if content_type == "text/html":
            text = re.sub(r"(?is)<(script|style).*?</\1>", " ", text)
            text = html.unescape(re.sub(r"<[^>]+>", " ", text))
        parts.append(text)

    return re.sub(r"[ \t\r\f\v]+", " ", "\n".join(parts))


def find_code(subject, body):
    """Returns the most likely one-time code, or None when the mail does not look like a code mail."""
    if not KEYWORDS.search(subject) and not KEYWORDS.search(body[:3000]):
        return None

    for text in (subject, body[:5000]):
        keyword_positions = [m.start() for m in KEYWORDS.finditer(text)]
        candidates = []
        for priority, pattern in enumerate(CODE_PATTERNS):
            for match in pattern.finditer(text):
                value = match.group()
                if YEAR.match(value):
                    continue
                if priority == 1 and not 6 <= len(re.sub(r"\D", "", value)) <= 8:
                    continue
                distance = min((abs(match.start() - k) for k in keyword_positions), default=0)
                candidates.append((distance > 200, distance, priority, value))

        if candidates:
            best = min(candidates)
            if not best[0] or text is subject:
                return best[3]

    return None


# --- Google sign-in -----------------------------------------------------------------------------

def http_json(url, data=None, token=None):
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    body = urllib.parse.urlencode(data).encode() if data else None
    request = urllib.request.Request(url, data=body, headers=headers)
    with urllib.request.urlopen(request, timeout=30, context=SSL_CONTEXT) as response:
        return json.loads(response.read())


def parse_app_key(text):
    """The application key is base64 of {"id": client_id, "secret": client_secret}."""
    text = re.sub(r"\s+", "", text or "")
    data = json.loads(base64.urlsafe_b64decode(text + "=" * (-len(text) % 4)))
    if not data.get("id") or not data.get("secret"):
        raise ValueError("incomplete key")

    return data


def derive_keys(password, salt):
    material = hashlib.scrypt(password.encode(), salt=salt, n=SCRYPT_N, r=8, p=1, maxmem=512 * 1024 * 1024, dklen=64)
    return material[:32], material[32:]


def keystream_xor(key, data):
    stream = b"".join(hmac.new(key, i.to_bytes(8, "big"), hashlib.sha256).digest() for i in range(len(data) // 32 + 1))
    return bytes(a ^ b for a, b in zip(data, stream))


def encrypt_app_key(app_key, password):
    salt = secrets.token_bytes(16)
    encryption_key, mac_key = derive_keys(password, salt)
    ciphertext = keystream_xor(encryption_key, json.dumps(app_key).encode())
    tag = hmac.new(mac_key, salt + ciphertext, hashlib.sha256).digest()
    return base64.b64encode(salt + tag + ciphertext).decode()


def decrypt_app_key(blob, password):
    """Returns the application key, or None when the password is wrong."""
    data = base64.b64decode(blob)
    salt, tag, ciphertext = data[:16], data[16:48], data[48:]
    encryption_key, mac_key = derive_keys(password, salt)
    if not hmac.compare_digest(tag, hmac.new(mac_key, salt + ciphertext, hashlib.sha256).digest()):
        return None

    return json.loads(keystream_xor(encryption_key, ciphertext))


def prompt(message, secret=False):
    if tk:
        root = tk.Tk()
        root.withdraw()
        root.attributes("-topmost", True)
        text = simpledialog.askstring(APP_NAME, message, parent=root, show="•" if secret else None)
        root.destroy()
        return text
    if shutil.which("zenity"):
        arguments = ["zenity", "--entry", "--title", APP_NAME, "--text", message] + (["--hide-text"] if secret else [])
        result = subprocess.run(arguments, capture_output=True, text=True)
        return result.stdout.strip() if result.returncode == 0 else None

    return input(message.replace("\n", " ") + " ")


def ask_app_key():
    if EMBEDDED_KEY:
        message = "Tape le mot de passe Gmail OTP\nque l'on t'a donné, puis clique sur OK."
        for attempt in range(5):
            password = prompt(message, secret=True)
            if password is None:
                sys.exit(0)
            app_key = decrypt_app_key(EMBEDDED_KEY, password.strip())
            if app_key:
                return app_key
            message = "Mot de passe incorrect.\nRéessaie, puis clique sur OK."
        sys.exit("Mot de passe incorrect.")

    return ask_raw_app_key()


def ask_raw_app_key():
    message = "Colle la clé d'application que l'on t'a envoyée,\npuis clique sur OK."
    for attempt in range(3):
        text = prompt(message)
        if text is None:
            sys.exit(0)
        try:
            return parse_app_key(text)
        except Exception:
            message = "Cette clé ne semble pas valide.\nRecolle-la en entier, puis clique sur OK."

    sys.exit("Clé d'application invalide.")


def authorize(app_key):
    """Opens the Google consent page and stores the refresh token."""
    verifier = secrets.token_urlsafe(64)
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()
    state = secrets.token_urlsafe(16)
    result = {}

    class Handler(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            query = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
            if query.get("state", [""])[0] == state:
                result.update({key: value[0] for key, value in query.items()})
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.end_headers()
            self.wfile.write("<h2>C'est bon ! Tu peux fermer cet onglet.</h2>".encode())

        def log_message(self, *args):
            pass

    server = http.server.HTTPServer(("127.0.0.1", 0), Handler)
    redirect_uri = f"http://127.0.0.1:{server.server_port}"
    url = AUTH_URI + "?" + urllib.parse.urlencode({
        "client_id": app_key["id"],
        "redirect_uri": redirect_uri,
        "response_type": "code",
        "scope": GMAIL_SCOPE,
        "access_type": "offline",
        "prompt": "consent",
        "code_challenge": challenge,
        "code_challenge_method": "S256",
        "state": state,
    })
    print("La page Google s'ouvre dans ton navigateur : choisis ton compte puis autorise l'accès.")
    webbrowser.open(url)
    while "code" not in result and "error" not in result:
        server.handle_request()

    if "error" in result:
        sys.exit("Accès refusé sur la page Google.")

    token = http_json(TOKEN_URI, {
        "client_id": app_key["id"],
        "client_secret": app_key["secret"],
        "code": result["code"],
        "code_verifier": verifier,
        "grant_type": "authorization_code",
        "redirect_uri": redirect_uri,
    })
    write_private(TOKEN_PATH, {"refresh_token": token["refresh_token"]})


def write_private(path, data):
    write_private_text(path, json.dumps(data))


def write_private_text(path, text):
    """Creates the file readable by its owner only (0600 from the start, not chmod afterwards)."""
    path.unlink(missing_ok=True)
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(descriptor, "w", encoding="utf-8") as file:
        file.write(text)


class GmailApi:
    def __init__(self, app_key):
        self.app_key = app_key
        self.refresh_token = json.loads(TOKEN_PATH.read_text(encoding="utf-8"))["refresh_token"]
        self.access_token = None
        self.expires_at = 0

    def get(self, path, **params):
        if time.time() > self.expires_at - 60:
            token = http_json(TOKEN_URI, {
                "client_id": self.app_key["id"],
                "client_secret": self.app_key["secret"],
                "refresh_token": self.refresh_token,
                "grant_type": "refresh_token",
            })
            self.access_token = token["access_token"]
            self.expires_at = time.time() + token["expires_in"]

        query = urllib.parse.urlencode(params)
        return http_json(f"{GMAIL_API}/{path}?{query}", token=self.access_token)


def watch_gmail(app_key, codes):
    history_id = None
    seen = set()

    while True:
        try:
            api = GmailApi(app_key)
            if history_id is None:
                history_id = api.get("profile")["historyId"]
            log("connecté à Gmail")

            while True:
                response = api.get("history", startHistoryId=history_id, historyTypes="messageAdded", labelId="INBOX")
                history_id = response.get("historyId", history_id)
                for entry in response.get("history", []):
                    for added in entry.get("messagesAdded", []):
                        message_id = added["message"]["id"]
                        if message_id not in seen:
                            seen.add(message_id)
                            check_message(api, message_id, codes)
                time.sleep(POLL_SECONDS)
        except urllib.error.HTTPError as error:
            details = error.read().decode(errors="replace")
            log(f"erreur Gmail {error.code}")
            if error.code == 404:
                history_id = None
            if "invalid_grant" in details:
                TOKEN_PATH.unlink(missing_ok=True)
                codes.put(("reauthorize", None, None))
                return
        except Exception as error:
            log(f"connexion perdue : {error!r}")

        time.sleep(5)


def check_message(api, message_id, codes):
    data = api.get(f"messages/{message_id}", format="raw")
    if time.time() - int(data["internalDate"]) / 1000 > MAX_MESSAGE_AGE_SECONDS:
        return

    message = email.message_from_bytes(base64.urlsafe_b64decode(data["raw"]))
    subject = decoded(message["Subject"])
    name, address = email.utils.parseaddr(decoded(message["From"]))
    code = find_code(subject, message_text(message))
    if code:
        log(f"code reçu de {address}")
        codes.put((code, name or address, subject))


# --- Notifications ------------------------------------------------------------------------------

WINDOWS_TOAST = r"""
[Windows.UI.Notifications.ToastNotificationManager, Windows.UI.Notifications, ContentType = WindowsRuntime] | Out-Null
$xml = [Windows.UI.Notifications.ToastNotificationManager]::GetTemplateContent([Windows.UI.Notifications.ToastTemplateType]::ToastText02)
$texts = $xml.GetElementsByTagName('text')
$texts.Item(0).AppendChild($xml.CreateTextNode($env:OTP_TITLE)) | Out-Null
$texts.Item(1).AppendChild($xml.CreateTextNode($env:OTP_BODY)) | Out-Null
$app = '{1AC14E77-02E7-4E5D-B744-2EB1AE5198B7}\WindowsPowerShell\v1.0\powershell.exe'
[Windows.UI.Notifications.ToastNotificationManager]::CreateToastNotifier($app).Show([Windows.UI.Notifications.ToastNotification]::new($xml))
"""


def notify_windows(title, body):
    # Texts go through environment variables, never into the script itself.
    subprocess.run(
        ["powershell", "-NoProfile", "-NonInteractive", "-Command", WINDOWS_TOAST],
        env={**os.environ, "OTP_TITLE": title, "OTP_BODY": body},
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        check=True, timeout=20,
    )


def notify_mac(title, body):
    subprocess.run(
        ["osascript", "-e", "on run argv", "-e",
         'display notification (item 2 of argv) with title (item 1 of argv) sound name "Glass"',
         "-e", "end run", title, body],
        check=True, timeout=20,
    )


# --- Popup -------------------------------------------------------------------------------------

class Popup:
    def __init__(self, codes):
        self.codes = codes
        self.root = tk.Tk()
        self.root.withdraw()
        self.root.after(200, self.poll)

    def poll(self):
        try:
            while True:
                code, sender, subject = self.codes.get_nowait()
                if code == "reauthorize":
                    self.reauthorize()
                elif code == "copy":
                    self.copy(None, sender)
                else:
                    self.notify(code, sender, subject)
        except queue.Empty:
            pass
        self.root.after(200, self.poll)

    def notify(self, code, sender, subject):
        """Native notification: clickable "Copier" on Linux; elsewhere the code is copied right away."""
        title = f"Code : {code}"
        system = platform.system()

        if system == "Linux" and shutil.which("notify-send"):
            threading.Thread(target=self.linux_notification, args=(code, title, f"{sender}\n{subject}"), daemon=True).start()
            return

        self.copy(None, code)
        body = f"Copié dans le presse-papiers\n{sender}"
        try:
            if system == "Windows":
                notify_windows(title, body)
                return
            if system == "Darwin":
                notify_mac(title, body)
                return
        except Exception as error:
            log(f"notification impossible : {error!r}")

        self.show(code, sender, subject)

    def linux_notification(self, code, title, body):
        result = subprocess.run(
            ["notify-send", "-a", APP_NAME, "-i", "mail-unread", "-u", "critical",
             "-A", "default=Copier", "-A", "copy=Copier", "--wait", title, body],
            capture_output=True, text=True,
        )
        if result.stdout.strip():
            self.codes.put(("copy", code, None))

    def show(self, code, sender, subject):
        window = tk.Toplevel(self.root)
        window.title(APP_NAME)
        window.attributes("-topmost", True)
        window.resizable(False, False)
        frame = tk.Frame(window, padx=18, pady=14)
        frame.pack()
        tk.Label(frame, text=sender, font=("TkDefaultFont", 10, "bold")).pack(anchor="w")
        tk.Label(frame, text=subject[:60], fg="#555").pack(anchor="w")
        tk.Label(frame, text=code, font=("TkDefaultFont", 26, "bold")).pack(pady=8)
        buttons = tk.Frame(frame)
        buttons.pack(fill="x")
        tk.Button(buttons, text="Copier", width=12, command=lambda: self.copy(window, code)).pack(side="left")
        tk.Button(buttons, text="Fermer", width=10, command=window.destroy).pack(side="right")

        window.update_idletasks()
        x = window.winfo_screenwidth() - window.winfo_width() - 30
        y = window.winfo_screenheight() - window.winfo_height() - 90
        window.geometry(f"+{x}+{y}")
        window.bell()
        window.after(POPUP_SECONDS * 1000, lambda: window.winfo_exists() and window.destroy())

    def copy(self, window, code):
        if re.fullmatch(r"[\d -]+", code):
            code = re.sub(r"\D", "", code)
        self.root.clipboard_clear()
        self.root.clipboard_append(code)
        self.root.update()
        if window:
            window.destroy()
        self.root.after(CLIPBOARD_CLEAR_SECONDS * 1000, lambda: self.clear(code))

    def clear(self, code):
        try:
            if self.root.clipboard_get() == code:
                self.root.clipboard_clear()
        except tk.TclError:
            pass

    def reauthorize(self):
        window = tk.Toplevel(self.root)
        window.title(APP_NAME)
        window.attributes("-topmost", True)
        tk.Label(window, text="L'accès à Gmail a expiré.", padx=18, pady=12).pack()
        tk.Button(window, text="Se reconnecter", command=lambda: (window.destroy(), restart())).pack(pady=(0, 12))


def tell(message):
    print(message)
    if tk:
        root = tk.Tk()
        root.withdraw()
        root.attributes("-topmost", True)
        messagebox.showinfo(APP_NAME, message, parent=root)
        root.destroy()


def restart():
    # Without --run the program redoes the Google sign-in (the token was deleted), then relaunches itself.
    subprocess.Popen(installed_command()[:-1])
    os._exit(0)


# --- Start with the computer -------------------------------------------------------------------

def installed_command():
    """Command that starts the installed copy in background mode."""
    if not FROZEN:
        return [python_without_console(), str(INSTALLED_SCRIPT), "--run"]

    executable = Path(sys.executable)
    if platform.system() == "Darwin" and ".app/" in str(executable):
        bundle = next(p for p in executable.parents if p.suffix == ".app")
        return [str(HOME_DIR / bundle.name / executable.relative_to(bundle)), "--run"]

    return [str(HOME_DIR / executable.name), "--run"]


def copy_installed():
    """Keeps a copy in HOME_DIR, so the downloaded file can be deleted."""
    if not FROZEN:
        if Path(__file__).resolve() != INSTALLED_SCRIPT.resolve():
            shutil.copyfile(__file__, INSTALLED_SCRIPT)
        return

    executable = Path(sys.executable)
    if platform.system() == "Darwin" and ".app/" in str(executable):
        bundle = next(p for p in executable.parents if p.suffix == ".app")
        target = HOME_DIR / bundle.name
        if bundle.resolve() != target.resolve():
            shutil.rmtree(target, ignore_errors=True)
            shutil.copytree(bundle, target, symlinks=True)
            # The user already allowed the downloaded app: do not make Gatekeeper ask again for the copy.
            subprocess.run(["xattr", "-dr", "com.apple.quarantine", str(target)], check=False)
        return

    target = HOME_DIR / executable.name
    if executable.resolve() != target.resolve():
        temporary = target.with_name(target.name + ".new")
        shutil.copy2(executable, temporary)
        os.replace(temporary, target)


def python_without_console():
    executable = Path(sys.executable)
    if platform.system() == "Windows" and executable.name.lower() == "python.exe":
        windowless = executable.with_name("pythonw.exe")
        if windowless.exists():
            return str(windowless)

    return str(executable)


def install_autostart():
    system = platform.system()
    command = installed_command()

    if system == "Windows":
        startup = Path(os.environ["APPDATA"]) / "Microsoft/Windows/Start Menu/Programs/Startup"
        (startup / "gmail-otp.vbs").write_text(
            'CreateObject("WScript.Shell").Run "' + " ".join('""' + part + '""' for part in command) + '", 0\n',
            encoding="utf-8",
        )
    elif system == "Darwin":
        agents = Path.home() / "Library/LaunchAgents"
        agents.mkdir(parents=True, exist_ok=True)
        plist = agents / "com.gmail-otp.plist"
        arguments = "".join(f"<string>{html.escape(part)}</string>" for part in command)
        plist.write_text(
            '<?xml version="1.0" encoding="UTF-8"?>\n'
            '<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">\n'
            '<plist version="1.0"><dict>'
            "<key>Label</key><string>com.gmail-otp</string>"
            f"<key>ProgramArguments</key><array>{arguments}</array>"
            "<key>RunAtLoad</key><true/>"
            "</dict></plist>\n",
            encoding="utf-8",
        )
    else:
        autostart = Path.home() / ".config/autostart"
        autostart.mkdir(parents=True, exist_ok=True)
        (autostart / "gmail-otp.desktop").write_text(
            "[Desktop Entry]\nType=Application\nName=Gmail OTP\n"
            "Exec=" + " ".join(f'"{part}"' for part in command) + "\nX-GNOME-Autostart-enabled=true\n",
            encoding="utf-8",
        )


def uninstall():
    for path in (
        Path(os.environ.get("APPDATA", "")) / "Microsoft/Windows/Start Menu/Programs/Startup/gmail-otp.vbs",
        Path.home() / "Library/LaunchAgents/com.gmail-otp.plist",
        Path.home() / ".config/autostart/gmail-otp.desktop",
    ):
        if path.is_file():
            path.unlink()
    shutil.rmtree(HOME_DIR, ignore_errors=True)
    print("Gmail OTP est désinstallé. Redémarre l'ordinateur pour l'arrêter complètement.")


# --- Main --------------------------------------------------------------------------------------

def embed_key(client_secret_path):
    """Maintainer command: encrypts the OAuth client with a password and writes it into this file."""
    client = json.loads(Path(client_secret_path).read_text(encoding="utf-8"))["installed"]
    password = getpass.getpass("Mot de passe à donner aux utilisateurs : ")
    if password != getpass.getpass("Retape-le : "):
        sys.exit("Les deux mots de passe sont différents.")
    if len(password) < 16:
        sys.exit("Trop court : prends au moins 4 mots, par exemple cactus-velo-orage-lundi.")

    blob = encrypt_app_key({"id": client["client_id"], "secret": client["client_secret"]}, password)
    source = Path(__file__).read_text(encoding="utf-8")
    source = re.sub(r'^EMBEDDED_KEY = ".*"$', f'EMBEDDED_KEY = "{blob}"', source, count=1, flags=re.M)
    Path(__file__).write_text(source, encoding="utf-8")
    print("Clé chiffrée enregistrée dans", __file__)


def main():
    if "--embed-key" in sys.argv:
        embed_key(sys.argv[sys.argv.index("--embed-key") + 1])
        return

    if "--uninstall" in sys.argv:
        uninstall()
        return

    if tk is None:
        sys.exit("Il manque tkinter. Sur Ubuntu/Debian : sudo apt install python3-tk")

    HOME_DIR.mkdir(exist_ok=True)

    if KEY_PATH.exists():
        app_key = json.loads(KEY_PATH.read_text(encoding="utf-8"))
    else:
        app_key = ask_app_key()
        write_private(KEY_PATH, app_key)

    if not TOKEN_PATH.exists():
        authorize(app_key)

    if "--run" not in sys.argv:
        # Started by hand: stop a running copy (update), install, then launch the background copy and quit.
        try:
            token = INSTANCE_TOKEN_PATH.read_text(encoding="utf-8").strip()
            with socket.create_connection(("127.0.0.1", SINGLE_INSTANCE_PORT), timeout=2) as connection:
                connection.sendall(token.encode())
            time.sleep(1.5)
        except OSError:
            pass

        copy_installed()
        install_autostart()
        subprocess.Popen(
            installed_command(),
            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            start_new_session=True,
            creationflags=getattr(subprocess, "DETACHED_PROCESS", 0),
        )
        tell("C'est installé !\n\nQuand tu recevras un code par mail, une petite fenêtre l'affichera.\nGmail OTP démarrera tout seul avec l'ordinateur.")
        return

    try:
        lock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        lock.bind(("127.0.0.1", SINGLE_INSTANCE_PORT))
        lock.listen(1)
    except OSError:
        return  # already running

    # Only a process able to read INSTANCE_TOKEN_PATH (the same user) can stop this copy;
    # web pages or other users connecting to the port are ignored.
    instance_token = secrets.token_hex(32)
    write_private_text(INSTANCE_TOKEN_PATH, instance_token)

    def quit_when_asked():
        while True:
            connection, _ = lock.accept()
            try:
                connection.settimeout(2)
                received = connection.recv(len(instance_token)).decode(errors="replace")
            except OSError:
                received = ""
            finally:
                connection.close()
            if hmac.compare_digest(received, instance_token):
                os._exit(0)  # a newer copy is being installed

    threading.Thread(target=quit_when_asked, daemon=True).start()

    codes = queue.Queue()
    threading.Thread(target=watch_gmail, args=(app_key, codes), daemon=True).start()
    Popup(codes).root.mainloop()


if __name__ == "__main__":
    main()
