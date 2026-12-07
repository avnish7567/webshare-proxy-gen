#!/usr/bin/env python3
"""
Webshare Gen - by Avnish7567
GitHub  : https://github.com/avnish7567
Discord : https://discord.gg/vMyeqaewnC
"""

import argparse
import base64
import html
import threading
import os
import random
import re
import string
import sys
import time
from urllib.parse import parse_qs, quote, unquote, urljoin, urlparse

import requests
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, as_completed, wait
from pathlib import Path

                                                     
                                                   
WEBSHARE_API_BASE = "https://proxy.webshare.io/api/v2"
REGISTER_URL = f"{WEBSHARE_API_BASE}/register/"
ACTIVATION_STATUS_URL = f"{WEBSHARE_API_BASE}/activation/"
ACTIVATION_COMPLETE_URL = f"{WEBSHARE_API_BASE}/activation/complete/"

                                                                            
WEBSHARE_SITEKEY = "6LeHZ6UUAAAAAKat_YS--O2tj_by3gv3r_l03j9d"
WEBSHARE_SITEURL = "https://dashboard.webshare.io/register/"

                                                                                 
                                                                           
WEBSHARE_API_TOKEN = ""

                                                              
                                                                               
                                                                              
                         

                                                                                                                   
NOPECHA_API_BASE = "https://api.nopecha.com"
NOPECHA_API_KEY = ""                                                                                                    
NOPECHA_SOLVE_TIMEOUT = 120           
NOPECHA_POLL_SECONDS = 3           
NOPECHA_PROXY = ""                                                              
NOPECHA_USERAGENT = ""                                                   

                                                                                 
RECAPTCHA_TOKEN = ""

                       
                                                                           
                                                                           
                                                                         
                                                                
CAPTCHA_MODE = "manual"
CAPTCHA_TAB_TIMEOUT = 180                                                                                 


                                     
MAILTM_API_BASE = "https://api.mail.tm"
MAILTM_POLL_INTERVAL = 1

                                                                          
                                                                       
                                                  
MAIL_PROVIDER_ORDER = ["mailtm", "orvion", "meowmail"]
                                        
ORVION_API_BASE = "https://orvionx.tech/api"
ORVION_PREFERRED_DOMAIN = "orvionx.tech"
                                                                         
MEOWMAIL_API_BASE = "https://api.meowmail.in/api/v1"
MEOWMAIL_API_KEY = ""                                    
MEOWMAIL_DOMAIN = "meowmail.in"

                                                                                     
                                                          
WEBSHARE_PASSWORD = "YourSecurePass_2026!"                           
                                                          
MAIL_TIMEOUT = 180
                                                                            
                                                                  
REQUEST_TIMEOUT = 15
                                                                            
                                                                             
                                                                       
ACCOUNT_TIME_BUDGET = 300

                                                                     
WEBSHARE_LINK_RE = re.compile(r"https?://[^\s\"'<>]*webshare[^\s\"'<>]*", re.I)
                                                                             
ACTIVATION_TOKEN_PATH_RE = re.compile(r"/(?:activation|activate)/([^/?#]+)", re.I)


                                                                                
_USE_COLOR = sys.stdout.isatty() and not os.environ.get("NO_COLOR")


def _c(code: str, text: str) -> str:
    return f"\033[{code}m{text}\033[0m" if _USE_COLOR else text


def log(label: str, stage: str, msg: str, color: str = "36") -> None:
    """One clean staged line: `[label] STAGE    message` (colored on a TTY)."""
    tag = f"[{label}] " if label else ""
    print(f"{tag}{_c(color, stage.ljust(9))} {msg}", flush=True)


def _short(text, limit: int = 140) -> str:
    """First line of an error, truncated - keeps worker failures one-liners."""
    line = str(text).splitlines()[0] if str(text).splitlines() else ""
    return line if len(line) <= limit else line[:limit] + "..."


def _proxy_host_label(proxy_url: str) -> str:
    """`host:port` of a proxy URL for logs (never logs credentials)."""
    if not proxy_url:
        return "direct"
    parsed = urlparse(proxy_url)
    host = parsed.hostname or "proxy"
    return f"{host}:{parsed.port}" if parsed.port else host


                                                                       
class MailTMError(Exception):
    """Raised when the mail.tm API returns an error."""


class MailTMClient:
    """Minimal mail.tm API client built directly on requests."""

    def __init__(
        self,
        base_url: str = MAILTM_API_BASE,
        timeout: int = REQUEST_TIMEOUT,
        proxy_url: str = "",
    ):
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self.proxy_url = proxy_url
        self.session = requests.Session()
        self.session.headers.update({"Accept": "application/json"})
        self.token: str | None = None
        self.address: str | None = None
        self.password: str | None = None

    def close(self) -> None:
        self.session.close()

    def _request(self, method: str, path: str, **kwargs):
        url = path if path.startswith("http") else self.base_url + path
        headers = dict(kwargs.pop("headers", {}))
        if self.token:
            headers.setdefault("Authorization", f"Bearer {self.token}")
        if self.proxy_url and "proxies" not in kwargs:
            kwargs["proxies"] = {"http": self.proxy_url, "https": self.proxy_url}

        resp = self.session.request(
            method, url, headers=headers, timeout=self.timeout, **kwargs
        )
        if resp.status_code >= 400:
            raise MailTMError(
                f"mail.tm {method} {path} failed ({resp.status_code}): {resp.text[:300]}"
            )
        if resp.status_code == 204 or not resp.content:
            return None
        try:
            return resp.json()
        except ValueError:
            return resp.text

    @staticmethod
    def _random_string(length: int, alphabet: str) -> str:
        return "".join(random.choices(alphabet, k=length))

    @staticmethod
    def _members(data) -> list[dict]:
        """mail.tm returns either a plain list or a Hydra collection."""
        if isinstance(data, list):
            return data
        if isinstance(data, dict):
            return data.get("hydra:member", []) or []
        return []

    def _pick_domain(self) -> str:
        data = self._request("GET", "/domains", params={"page": 1})
        for domain in self._members(data):
            if domain.get("isActive", True) and not domain.get("isPrivate", False):
                return domain["domain"]
        raise MailTMError(
            "No active public mail.tm domain available "
            f"(response: {str(data)[:300]})"
        )

    def create_account(self) -> str:
        """Create a random mailbox and log in. Returns the email address."""
        domain = self._pick_domain()
        address = (
            self._random_string(10, string.ascii_lowercase + string.digits)
            + "@"
            + domain
        )
        password = self._random_string(16, string.ascii_letters + string.digits)

        self._request(
            "POST", "/accounts", json={"address": address, "password": password}
        )
        self.address = address
        self.password = password
        self.login(address, password)
        return address

    def login(self, address: str, password: str) -> str:
        data = self._request(
            "POST", "/token", json={"address": address, "password": password}
        )
        token = data.get("token") if isinstance(data, dict) else None
        if not token:
            raise MailTMError(f"mail.tm did not return a token: {data}")
        self.token = token
        return token

    def get_messages(self, page: int = 1) -> list[dict]:
        data = self._request("GET", "/messages", params={"page": page})
        return self._members(data)

    def iter_messages(self, max_pages: int = 10):
        page = 1
        while page <= max_pages:
            messages = self.get_messages(page)
            if not messages:
                return
            yield from messages
            page += 1

    def get_message(self, message_id: str) -> dict:
        data = self._request("GET", f"/messages/{message_id}")
        return data if isinstance(data, dict) else {}

    @staticmethod
    def _matches(message: dict, from_: str | None, subject: str | None) -> bool:
        sender = message.get("from") or {}
        if from_ is not None:
            haystack = f"{sender.get('address', '')} {sender.get('name', '')}".lower()
            if from_.lower() not in haystack:
                return False
        if subject is not None:
            if subject.lower() not in (message.get("subject") or "").lower():
                return False
        return True

    def wait_for_message(
        self,
        from_: str | None = None,
        subject: str | None = None,
        timeout: float = MAIL_TIMEOUT,
        interval: float = MAILTM_POLL_INTERVAL,
    ) -> dict:
        """Poll until a matching message arrives, or raise TimeoutError.

        Only page 1 is polled (newest first): these mailboxes are fresh and
        only ever receive the verification email, so this halves requests
        versus walking every page each poll.
        """
        deadline = time.monotonic() + timeout
        while True:
            try:
                messages = self.get_messages(page=1)
            except MailTMError:
                                                                               
                                                             
                if time.monotonic() >= deadline:
                    raise TimeoutError(f"No matching message within {timeout} seconds")
                time.sleep(interval)
                continue
            for message in messages:
                if self._matches(message, from_, subject):
                    return message
            if time.monotonic() >= deadline:
                raise TimeoutError(f"No matching message within {timeout} seconds")
            time.sleep(interval)



                                                                                     
class MailServiceError(Exception):
    """Raised when Orvion/MeowMail returns an error."""


def _payload_items(payload) -> list[dict]:
    """List items from a provider payload (bare list or wrapped in data/results/...)."""
    if isinstance(payload, list):
        return [item for item in payload if isinstance(item, dict)]
    if isinstance(payload, dict):
        for key in ("hydra:member", "member", "data", "items", "results"):
            value = payload.get(key)
            if isinstance(value, list):
                return [item for item in value if isinstance(item, dict)]
    return []


def _payload_data(payload) -> dict:
    """Inner `data` dict of an Orvion/Meow-style envelope (falls back to payload)."""
    if isinstance(payload, dict):
        inner = payload.get("data")
        if isinstance(inner, dict):
            return inner
        if isinstance(inner, list):
            return {"items": inner}
        return payload
    return {}


def _normalize_sender(value) -> dict:
    """Normalize a From value (dict or 'Name <a@b>' string) to {address, name}."""
    if isinstance(value, dict):
        return {
            "address": str(value.get("address") or value.get("email") or ""),
            "name": str(value.get("name") or ""),
        }
    text = str(value or "")
    match = re.search(r"<([^>]+)>", text)
    if match:
        return {"address": match.group(1).strip(), "name": text[: match.start()].strip()}
    return {"address": text.strip(), "name": ""}


def _normalize_message(raw: dict) -> dict:
    """Normalize provider message summaries to {id, subject, from:{address,name}}."""
    raw = raw if isinstance(raw, dict) else {}
    sender = raw.get("from") or raw.get("sender") or raw.get("mailed_by") or ""
    return {
        "id": raw.get("id"),
        "subject": str(raw.get("subject") or ""),
        "from": _normalize_sender(sender),
    }


class OrvionMailClient:
    """Orvion (orvionx.tech) disposable mailbox client (see /api-docs).

    Flow: GET /public-domains -> POST /temp/create {domain, username,
    password} -> accessToken; GET /temp/{token}/messages[/{id}] to read mail.
    Same interface as MailTMClient: create_account / wait_for_message /
    get_message / close, with messages normalized to {id, subject, from} and
    {text, html}.
    """

    def __init__(self, base_url: str = ORVION_API_BASE, timeout: int = REQUEST_TIMEOUT, proxy_url: str = ""):
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self.proxy_url = proxy_url
        self.session = requests.Session()
        self.session.headers.update(
            {
                "Accept": "application/json",
                "User-Agent": (
                    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/140.0 Safari/537.36"
                ),
            }
        )
        self.token: str | None = None
        self.address: str | None = None
        self.password: str | None = None

    def close(self) -> None:
        self.session.close()

    def _request(self, method: str, path: str, json_body=None):
        headers = {}
        if self.token:
            headers["Authorization"] = f"Bearer {self.token}"
        kwargs = {}
        if self.proxy_url:
            kwargs["proxies"] = {"http": self.proxy_url, "https": self.proxy_url}
        resp = self.session.request(
            method,
            self.base_url + path,
            headers=headers,
            json=json_body,
            timeout=self.timeout,
            **kwargs,
        )
        if resp.status_code >= 400:
            raise MailServiceError(
                f"orvion {method} {path} failed ({resp.status_code}): {resp.text[:250]}"
            )
        return resp

    @staticmethod
    def _json(resp):
        try:
            return resp.json()
        except ValueError:
            return {}

    def create_account(self) -> str:
        domains = _payload_items(self._json(self._request("GET", "/public-domains")))
        domain = ORVION_PREFERRED_DOMAIN
        names = [str(d.get("domain") or "") for d in domains]
        if domain not in names:
            if not names:
                raise MailServiceError("orvion returned no domains")
            domain = names[0]
        username = MailTMClient._random_string(12, string.ascii_lowercase + string.digits)
        password = MailTMClient._random_string(16, string.ascii_letters + string.digits)
        data = _payload_data(
            self._json(
                self._request(
                    "POST",
                    "/temp/create",
                    json_body={"domain": domain, "username": username, "password": password},
                )
            )
        )
        token = str(data.get("accessToken") or data.get("token") or "")
        address = str(data.get("address") or f"{username}@{domain}")
        if not token:
            raise MailServiceError("orvion did not return an access token")
        self.token = token
        self.address = address
        self.password = password
        return address

    def get_messages(self, page: int = 1) -> list[dict]:
        items = _payload_items(self._json(self._request("GET", f"/temp/{self.token}/messages")))
        return [_normalize_message(item) for item in items]

    def wait_for_message(self, from_=None, subject=None, timeout: float = MAIL_TIMEOUT, interval: float = MAILTM_POLL_INTERVAL) -> dict:
        deadline = time.monotonic() + timeout
        while True:
            try:
                messages = self.get_messages()
            except MailServiceError:
                if time.monotonic() >= deadline:
                    raise TimeoutError(f"No matching message within {timeout} seconds")
                time.sleep(interval)
                continue
            for message in messages:
                if MailTMClient._matches(message, from_, subject):
                    return message
            if time.monotonic() >= deadline:
                raise TimeoutError(f"No matching message within {timeout} seconds")
            time.sleep(interval)

    def get_message(self, message_id: str) -> dict:
        data = _payload_data(
            self._json(self._request("GET", f"/temp/{self.token}/messages/{message_id}"))
        )
        return {
            "text": str(data.get("text") or data.get("intro") or ""),
            "html": str(data.get("html") or ""),
            "subject": str(data.get("subject") or ""),
        }


class MeowMailClient:
    """MeowMail (meowmail.in) disposable inbox client - anonymous tier OK.

    Flow: POST /api/v1/inboxes {domain} -> {data:{address}}; GET
    /api/v1/inboxes/{address}/emails -> {data:[{id,sender,subject}]};
    GET /api/v1/emails/{id} -> {data:{text_body, html_body, ...}}.
    Optional MEOWMAIL_API_KEY raises limits (anonymous works without).
    Same normalized interface as MailTMClient.
    """

    def __init__(self, base_url: str = MEOWMAIL_API_BASE, timeout: int = REQUEST_TIMEOUT, proxy_url: str = ""):
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self.proxy_url = proxy_url
        self.session = requests.Session()
        self.session.headers.update({"Accept": "application/json"})
        if MEOWMAIL_API_KEY:
            self.session.headers["Authorization"] = f"Bearer {MEOWMAIL_API_KEY}"
        self.token: str | None = MEOWMAIL_API_KEY or None
        self.address: str | None = None
        self.password: str | None = None

    def close(self) -> None:
        self.session.close()

    def _request(self, method: str, path: str, json_body=None, params=None):
        kwargs = {}
        if self.proxy_url:
            kwargs["proxies"] = {"http": self.proxy_url, "https": self.proxy_url}
        resp = self.session.request(
            method,
            self.base_url + path,
            json=json_body,
            params=params,
            timeout=self.timeout,
            **kwargs,
        )
        if resp.status_code >= 400:
            raise MailServiceError(
                f"meowmail {method} {path} failed ({resp.status_code}): {resp.text[:250]}"
            )
        return resp

    @staticmethod
    def _json(resp):
        try:
            return resp.json()
        except ValueError:
            return {}

    def create_account(self) -> str:
        data = _payload_data(
            self._json(
                self._request("POST", "/inboxes", json_body={"domain": MEOWMAIL_DOMAIN})
            )
        )
        address = str(data.get("address") or "")
        if not address:
            raise MailServiceError("meowmail did not return an inbox address")
        self.address = address
        return address

    def get_messages(self, page: int = 1) -> list[dict]:
        payload = self._json(
            self._request("GET", f"/inboxes/{self.address}/emails", params={"limit": 20})
        )
        return [_normalize_message(item) for item in _payload_items(payload)]

    def wait_for_message(self, from_=None, subject=None, timeout: float = MAIL_TIMEOUT, interval: float = MAILTM_POLL_INTERVAL) -> dict:
        deadline = time.monotonic() + timeout
        while True:
            try:
                messages = self.get_messages()
            except MailServiceError:
                if time.monotonic() >= deadline:
                    raise TimeoutError(f"No matching message within {timeout} seconds")
                time.sleep(interval)
                continue
            for message in messages:
                if MailTMClient._matches(message, from_, subject):
                    return message
            if time.monotonic() >= deadline:
                raise TimeoutError(f"No matching message within {timeout} seconds")
            time.sleep(interval)

    def get_message(self, message_id: str) -> dict:
        data = _payload_data(self._json(self._request("GET", f"/emails/{message_id}")))
        return {
            "text": str(data.get("text_body") or data.get("text") or ""),
            "html": str(data.get("html_body") or data.get("html") or ""),
            "subject": str(data.get("subject") or ""),
        }


MAIL_CLIENT_CLASSES = {
    "mailtm": MailTMClient,
    "orvion": OrvionMailClient,
    "meowmail": MeowMailClient,
}


def _mail_client_with_proxy(old_client, proxy_url: str):
    """Clone a mail client (same login state) talking through a new proxy."""
    new_client = type(old_client).__new__(type(old_client))
    new_client.__dict__.update(getattr(old_client, "__dict__", {}))
    new_client.proxy_url = proxy_url
    if hasattr(old_client, "session"):
        session = requests.Session()
        try:
            session.headers.update(old_client.session.headers)
        except Exception:
            session.headers.update({"Accept": "application/json"})
        new_client.session = session
    return new_client


def _create_mailbox(label: str, proxy_url: str, pool, deadline: float):
    """Create a mailbox trying services in MAIL_PROVIDER_ORDER.

    mail.tm first; on throttle/failure the next service (orvion, then
    meowmail) is tried automatically - with proxy rotation between attempts.
    Returns (client, email, webshare_proxy, mail_proxy, provider_name).
    """
    web_proxy = proxy_url
    mail_proxy = proxy_url
    last_err = None

    def _left() -> float:
        return deadline - time.monotonic()

    def _check() -> None:
        if _left() <= 0:
            raise TimeoutError("skipped: stuck beyond time budget at MAIL")

    def _close(client) -> None:
        try:
            if client is not None:
                client.close()
        except Exception:
            pass

    def _rotate(reason: str) -> bool:
        nonlocal web_proxy, mail_proxy
        if pool is None:
            return False
        nxt = pool.next(exclude=web_proxy)
        if not nxt or nxt == web_proxy:
            return False
        log(label, "WARN", f"{reason} - switching proxy {_proxy_host_label(web_proxy)} -> {_proxy_host_label(nxt)}", "33")
        web_proxy = nxt
        mail_proxy = nxt
        return True

    providers = [name for name in MAIL_PROVIDER_ORDER if name in MAIL_CLIENT_CLASSES]
    for provider_index, provider_name in enumerate(providers):
                                                                         
                                                                              
        mail_proxy = web_proxy
        cls = MAIL_CLIENT_CLASSES[provider_name]
        max_attempts = 6 if provider_name == "mailtm" else 3
        backoff_step = 0
        for _attempt in range(max_attempts):
            _check()
            client = cls(proxy_url=mail_proxy)
            try:
                email = client.create_account()
            except TimeoutError:
                _close(client)
                raise
            except Exception as e:                                                     
                last_err = e
                _close(client)
                _check()
                throttled = "429" in str(e)
                if mail_proxy and pool is not None:
                    pool.mark_bad(mail_proxy, 60 if throttled else 300)
                if _rotate(f"{provider_name} {'throttled (429)' if throttled else 'mail failed'}"):
                    continue
                if throttled and backoff_step < 3:
                    wait = (2, 5, 10)[backoff_step]
                    backoff_step += 1
                    if _left() <= wait:
                        raise TimeoutError("skipped: mail throttled beyond time budget at MAIL")
                    log(label, "WARN", f"{provider_name} throttled (429) - retry in {wait}s...", "33")
                    time.sleep(wait)
                    continue
                if mail_proxy:
                    log(label, "WARN", f"{provider_name} via proxy failed ({_short(e, 80)}); retrying direct...", "33")
                    mail_proxy = ""
                    continue
                break                 
            return client, email, web_proxy, mail_proxy, provider_name
        if provider_index < len(providers) - 1:
            log(
                label,
                "WARN",
                f"{provider_name} unavailable ({_short(last_err, 100)}) - switching mail service to {providers[provider_index + 1]}...",
                "33",
            )
    raise RuntimeError(f"all mail services failed: {_short(last_err, 160)}")


                                                                       
class NopeChError(Exception):
    """Raised when the NopeCHA API returns an error or times out."""


class NopeCHASolver:
    """Minimal NopeCHA API client: reCAPTCHA token generation.

    Endpoints (per https://developers.nopecha.com/token/recaptcha2):
        POST https://api.nopecha.com/token/ -> start a recaptcha2 job
        GET  https://api.nopecha.com/token/ -> {key, type, id} -> {data: token}
    """

    def __init__(
        self,
        api_key: str,
        base_url: str = NOPECHA_API_BASE,
        timeout: float = NOPECHA_SOLVE_TIMEOUT,
    ):
        self.api_key = api_key
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout

    def _request(self, method: str, path: str, **kwargs) -> dict:
        url = self.base_url + path
        resp = requests.request(method, url, timeout=self.timeout, **kwargs)
        try:
            data = resp.json()
        except ValueError:
            data = {}
        if resp.status_code >= 400:
            raise NopeChError(
                f"NopeCHA {method} {path} failed: {data.get('message') or data.get('error') or resp.text}"
            )
        if isinstance(data, dict) and data.get("error"):
            raise NopeChError(f"NopeCHA error: {data.get('error')}")
        return data if isinstance(data, dict) else {}

    def solve(
        self,
        sitekey: str,
        siteurl: str,
        *,
        useragent: str = "",
        proxy: str = "",
        enterprise: bool = False,
        timeout: float = NOPECHA_SOLVE_TIMEOUT,
    ) -> str:
        """Create a reCAPTCHA v2 token job and poll until it is solved."""
        payload = {
            "key": self.api_key,
            "type": "recaptcha2",
            "sitekey": sitekey,
            "url": siteurl,
        }
        if enterprise:
            payload["enterprise"] = True
        if useragent:
            payload["useragent"] = useragent
        if proxy:
            payload["proxy"] = proxy

        created = self._request("POST", "/token/", json=payload)
        job_id = created.get("data")
        if not job_id:
            raise NopeChError(f"NopeCHA did not return a job id: {created}")

        print(f"[*] NopeCHA reCAPTCHA task created: {job_id}")
        deadline = time.monotonic() + timeout
        last_status = "pending"
        while time.monotonic() < deadline:
            result = self._request(
                "GET",
                "/token/",
                params={
                    "key": self.api_key,
                    "type": "recaptcha2",
                    "id": job_id,
                },
            )
            data = result.get("data")
            token = str(data).strip() if data is not None else ""
            if token and token.startswith("03A"):
                return token
            last_status = str(result.get("status") or result.get("state") or "pending")
            time.sleep(NOPECHA_POLL_SECONDS)

        raise NopeChError(
            f"NopeCHA did not return a reCAPTCHA token in time (last status: {last_status})"
        )


                                                        
def _clean_link(link: str) -> str:
    """Strip punctuation that commonly trails a URL inside an email body."""
    return link.rstrip(".,;:)\"'<>")


def _message_bodies(message: dict) -> tuple[str, str]:
    """Return (text, html) bodies from a mail.tm message, normalizing html."""
    text = message.get("text") or ""
    html_body = message.get("html") or ""
    if isinstance(html_body, list):
        html_body = "\n".join(str(part) for part in html_body)
    return text, html_body


def find_activation_links(text: str, html_body: str = "") -> list[str]:
    """All Webshare links in the email, best activation candidate first.

    Webshare's email service rewrites links through a click tracker
    (e.g. http://url3364.webshare.io/ls/click?upn=...), so prefer a direct
    dashboard activation link when present. Open-tracking pixel links
    (/wf/open) are deprioritised below everything: they never lead anywhere.
    """
    candidates: list[str] = []
    seen: set[str] = set()
    for body in (text or "", html_body or ""):
                                                                                     
        for link in WEBSHARE_LINK_RE.findall(html.unescape(body)):
            link = _clean_link(link)
            if link and link not in seen:
                seen.add(link)
                candidates.append(link)

    def score(item: tuple[int, str]) -> tuple[int, int]:
        idx, link = item
        parsed = urlparse(link)
        host = (parsed.hostname or "").lower()
        path = parsed.path.lower()
        value = 0
        if "/wf/open" in path:
            value -= 30                                                  
        if re.match(r"url\d+\.webshare\.io$", host) or "/ls/click" in path:
            value -= 5                                                      
        if "activation" in path or "activate" in path:
            value += 3
        if host == "dashboard.webshare.io":
            value += 1
        if _token_candidates_from_url(link):
            value += 10                                                        
        return (value, -idx)

    ranked = sorted(enumerate(candidates), key=score, reverse=True)
    return [link for _idx, link in ranked]


def find_activation_link(text: str, html_body: str = "") -> str | None:
    """Best activation link in the email (see find_activation_links)."""
    links = find_activation_links(text, html_body)
    return links[0] if links else None


                                                                            
                                                                         
                                            
_TOKEN_STOPWORDS = {
    "activation",
    "activate",
    "activated",
    "confirm",
    "complete",
    "completed",
    "verify",
    "verified",
    "verification",
    "register",
    "registration",
    "login",
    "dashboard",
    "email",
    "account",
    "welcome",
    "click",
    "ls",
}


def _valid_token_candidate(value: str) -> bool:
    value = (value or "").strip().strip("\"'<>")
    return len(value) >= 4 and value.lower() not in _TOKEN_STOPWORDS


def _token_candidates_from_url(url: str, depth: int = 0) -> list[str]:
    """Collect activation-token candidates from a (possibly wrapped) URL.

    Handles: /activation/<token>/confirm/, /activation/confirm/<token>/,
    ?activation_token=..., nested percent-encoded URLs in query values, and
    SendGrid-style click-tracking URLs whose `upn` parameter base64-encodes
    the real destination URL.
    """
    candidates: list[str] = []

    def add(value: str) -> None:
        value = unquote(str(value or "")).strip()
        if _valid_token_candidate(value) and value not in candidates:
            candidates.append(value)

    if not url or depth > 3:
        return candidates

    parsed = urlparse(url)
    query = parse_qs(parsed.query)

                                 
    for key in ("activation_token", "token", "code", "key", "t"):
        for value in query.get(key, []):
            add(value)

                                                                           
    for value in query.get("upn", []):
        payloads = [value]
        if "." in value:
            payloads.append(value.split(".", 1)[-1])
        for payload in payloads:
            payload = payload.strip()
            if not payload:
                continue
            padded = payload + "=" * (-len(payload) % 4)
            try:
                decoded = base64.urlsafe_b64decode(padded.encode()).decode("utf-8", "ignore")
            except Exception:
                continue
            if decoded and ("activation" in decoded or decoded.startswith("http")):
                for tok in _token_candidates_from_url(decoded, depth + 1):
                    add(tok)
                for nested in WEBSHARE_LINK_RE.findall(decoded):
                    for tok in _token_candidates_from_url(nested, depth + 1):
                        add(tok)

                                                              
    for values in query.values():
        for value in values:
            decoded_value = unquote(value)
            if decoded_value != value and (
                decoded_value.startswith("http") or "/activation" in decoded_value
            ):
                for tok in _token_candidates_from_url(decoded_value, depth + 1):
                    add(tok)

                                                                             
    segments = [unquote(seg) for seg in parsed.path.split("/") if seg]
    lowered = [seg.lower() for seg in segments]
    for i, seg in enumerate(lowered):
        if seg in ("activation", "activate"):
            if i + 1 < len(segments):
                add(segments[i + 1])
            if i + 2 < len(segments) and lowered[i + 1] == "confirm":
                add(segments[i + 2])
        if seg == "confirm":
            if i > 0:
                add(segments[i - 1])
            if i + 1 < len(segments):
                add(segments[i + 1])

                                                                         
    for seg in segments:
        if len(seg) >= 16 and re.fullmatch(r"[A-Za-z0-9_\-]+", seg):
            add(seg)

    return candidates


def extract_activation_token(link: str) -> str | None:
    """Extract the best activation-token candidate from a Webshare URL."""
    candidates = _token_candidates_from_url(link)
    return candidates[0] if candidates else None


def _resolve_activation_tokens(link: str, proxy_url: str = "") -> list[str]:
    """Resolve an email activation link to real token candidate(s).

    Follows the redirect chain manually (mail trackers -> dashboard activation
    page), collecting token candidates from every hop's URL and body, so the
    exact route shape (/activation/<token>/confirm/ vs
    /activation/confirm/<token>/) doesn't matter. Also follows JS/meta-refresh
    redirects used by some trackers.
    """
    tokens: list[str] = []

    def add_tokens(new_tokens: list[str]) -> None:
        for tok in new_tokens:
            if _valid_token_candidate(tok) and tok not in tokens:
                tokens.append(tok)

    add_tokens(_token_candidates_from_url(link))

    current = link
    for _hop in range(8):
        try:
            resp = requests.get(
                current,
                timeout=REQUEST_TIMEOUT,
                allow_redirects=False,
                **_proxies_kwarg(proxy_url),
            )
        except Exception as e:
            print(f"[!] Could not follow activation link: {e}")
            break

        body = getattr(resp, "text", "") or ""
        if body and len(body) < 200_000:
            for cand_link in WEBSHARE_LINK_RE.findall(html.unescape(body)):
                add_tokens(_token_candidates_from_url(_clean_link(cand_link)))

        location = resp.headers.get("Location") if getattr(resp, "headers", None) else None
        if resp.status_code in (301, 302, 303, 307, 308) and location:
            next_url = urljoin(current, location)
            add_tokens(_token_candidates_from_url(next_url))
            if next_url == current:
                break
            current = next_url
            continue

                                                                               
        next_url = None
        if body and len(body) < 200_000:
            match = re.search(
                r"(?:window\.)?location(?:\.href)?\s*=\s*['\"]([^'\"]+)['\"]", body
            ) or re.search(
                r"<meta[^>]+http-equiv=['\"]?refresh['\"]?[^>]*content=['\"][^'\"]*url=([^'\"]+)['\"]",
                body,
                re.I,
            )
            if match:
                next_url = urljoin(current, html.unescape(match.group(1).strip()))
        if next_url and next_url != current:
            add_tokens(_token_candidates_from_url(next_url))
            current = next_url
            continue
        break

    return tokens


def activate_webshare(
    activation_url: str | list[str], api_token: str | None = None, proxy_url: str = ""
) -> str | None:
    """Complete email verification through the documented API endpoint.

    Accepts one link or a ranked list of links from the email. Each link is
    resolved through its tracking redirects to real activation-token
    candidate(s), and each candidate is tried (wrong guesses just return
    400) until one succeeds. Returns the (possibly refreshed) API token on
    success, otherwise None.
    """
    links = [activation_url] if isinstance(activation_url, str) else list(activation_url)
    links = [link for link in links if link]
    if not links:
        print("[!] Could not extract an activation token from the link.")
        return None

    headers = {"Accept": "application/json"}
    if api_token:
        headers["Authorization"] = f"Token {api_token}"

    tried_any_token = False
    for link in links:
        tokens = _resolve_activation_tokens(link, proxy_url)
        for token in tokens:
            tried_any_token = True
            try:
                resp = requests.post(
                    ACTIVATION_COMPLETE_URL,
                    json={"activation_token": token},
                    headers=headers,
                    timeout=REQUEST_TIMEOUT,
                    **_proxies_kwarg(proxy_url),
                )
            except Exception as e:
                print(f"[!] Activation request error: {e}")
                return None

            if resp.status_code == 200:
                try:
                    data = resp.json()
                except ValueError:
                    data = {}
                return data.get("token") or api_token
            log("", "WARN", f"Activation token rejected ({resp.status_code}) - trying next candidate...", "33")

    if not tried_any_token:
        print("[!] Could not extract an activation token from any link in the email.")
        for link in links[:5]:
            print(f"    link tried: {link[:140]}")
    return None


def activation_status(api_token: str, proxy_url: str = "") -> bool | None:
    """Return True if the account's email is verified, None if unknown."""
    try:
        resp = requests.get(
            ACTIVATION_STATUS_URL,
            headers={
                "Authorization": f"Token {api_token}",
                "Accept": "application/json",
            },
            timeout=REQUEST_TIMEOUT,
            **_proxies_kwarg(proxy_url),
        )
    except Exception:
        return None
    if resp.status_code != 200:
        return None
    try:
        return bool(resp.json().get("email_is_verified"))
    except ValueError:
        return None


                                                                    
                                                                                
                                  
                                                                         
DATA_DIR = Path(__file__).resolve().parent / "data"
DATA_DIR.mkdir(exist_ok=True)

PROXY_FILE = DATA_DIR / "proxy.txt"
GENPROXY_FILE = DATA_DIR / "genproxy.txt"
OLD_PROXIES_FILE = DATA_DIR / "proxies.txt"
PROXIES_FILE = GENPROXY_FILE                                          
FREE_PROXY_COUNT = 10


def _normalize_proxy_line(line: str) -> str:
    """Normalize a proxy.txt line to a proxy URL ('' for blank/comment lines).

    Accepts: http://user:pass@host:port, user:pass@host:port, host:port,
    and host:port:user:pass.
    """
    line = (line or "").strip()
    if not line or line.startswith("#"):
        return ""
    if line.startswith(("http://", "https://", "socks5://", "socks4://")):
        return line
    parts = line.split(":")
    if len(parts) == 4 and parts[1].isdigit():
        host, port, user, password = parts
        return f"http://{quote(user, safe='')}:{quote(password, safe='')}@{host}:{port}"
    return "http://" + line


def load_input_proxies(path: Path = PROXY_FILE) -> list[str]:
    """Load generation proxies from proxy.txt (normalized, de-duplicated)."""
    if not path.exists():
        return []
    proxies: list[str] = []
    for line in path.read_text(encoding="utf-8", errors="ignore").splitlines():
        normalized = _normalize_proxy_line(line)
        if normalized and normalized not in proxies:
            proxies.append(normalized)
    if proxies:
        print(f"[*] Loaded {len(proxies)} gen proxies from {path.name} (Webshare requests will use them, rotating per account).")
    return proxies


def _migrate_old_proxies_file() -> None:
    """One-time rename: preserve existing proxies.txt content into genproxy.txt."""
    try:
        if not GENPROXY_FILE.exists() and OLD_PROXIES_FILE.exists():
            import shutil

            shutil.copy2(OLD_PROXIES_FILE, GENPROXY_FILE)
            print(f"[*] Migrated existing {OLD_PROXIES_FILE.name} -> {GENPROXY_FILE.name} (your generated proxies are preserved).")
    except Exception as e:
        print(f"[!] Could not migrate proxies.txt to genproxy.txt: {e}")


class GenProxyPool:
    """Deal-out proxy allocation: every thread/account gets a NEW proxy.

    next() deals each proxy.txt proxy exactly once - no repeats until every
    proxy has been handed out - then the deck reshuffles for the next cycle
    (skipping any marked bad). On throttle/dead-proxy the worker mark_bad()s
    its proxy and next(exclude=current) deals the next unused one instead of
    pausing everyone.
    """

    def __init__(self, proxies):
        self._proxies = list(proxies or [])
        self._deck = list(self._proxies)                              
        self._lock = threading.Lock()
        self._bad_until: dict[str, float] = {}

    def __len__(self):
        return len(self._proxies)

    def __bool__(self):
        return bool(self._proxies)

    def _usable(self, candidate: str, exclude: str, now: float) -> bool:
        return candidate != exclude and self._bad_until.get(candidate, 0.0) <= now

    def next(self, exclude: str = "") -> str:
        """Deal the next unused proxy ('' when none usable besides exclude/bad).

        When the deck runs out it reshuffles (second cycle), still skipping
        the excluded and currently-bad proxies.
        """
        with self._lock:
            if not self._proxies:
                return ""
            now = time.monotonic()
            for idx, candidate in enumerate(self._deck):
                if self._usable(candidate, exclude, now):
                    return self._deck.pop(idx)
                                                                            
            self._deck = [
                p for p in self._proxies if self._usable(p, exclude, now)
            ]
            return self._deck.pop(0) if self._deck else ""

    def mark_bad(self, proxy_url: str, seconds: float = 300) -> None:
        if proxy_url:
            with self._lock:
                self._bad_until[proxy_url] = time.monotonic() + max(1.0, float(seconds))


def _proxies_kwarg(proxy_url: str) -> dict:
    """requests `proxies=` kwarg for one proxy URL ({} = direct)."""
    if not proxy_url:
        return {}
    return {"proxies": {"http": proxy_url, "https": proxy_url}}


def fetch_webshare_proxies(api_token: str, proxy_url: str = "") -> list[dict]:
    """Fetch the free proxy list from the Webshare API and return usable proxies."""
    resp = requests.get(
        f"{WEBSHARE_API_BASE}/proxy/list/?mode=direct&page=1&page_size=25",
        headers={
            "Authorization": f"Token {api_token}",
            "Accept": "application/json",
        },
        timeout=REQUEST_TIMEOUT,
        **_proxies_kwarg(proxy_url),
    )
    if resp.status_code != 200:
        raise RuntimeError(f"Webshare proxy list failed: {resp.status_code} {resp.text[:300]}")
    data = resp.json()
    results = data.get("results") if isinstance(data, dict) else data
    if not isinstance(results, list):
        raise RuntimeError(f"Webshare proxy list response has no results: {str(data)[:300]}")
    valid = [p for p in results if isinstance(p, dict) and p.get("valid")]
    return valid[:FREE_PROXY_COUNT]


ACCOUNTS_FILE = DATA_DIR / "accounts.txt"
EMPTYACC_FILE = DATA_DIR / "emptyacc.txt"                                                          
OLD_FETCHEDACC_FILE = Path(__file__).with_name("fetchedacc.txt")
FETCHEDACC_FILE = EMPTYACC_FILE                                          
_FILE_LOCK = threading.Lock()


def _proxy_lines(proxies: list[dict]) -> list[str]:
    """Format proxy dicts as `user:pass@host:port` lines."""
    lines: list[str] = []
    for p in proxies:
        host = str(p.get("proxy_address") or "").strip()
        port = p.get("port")
        user = str(p.get("username") or "").strip()
        password = str(p.get("password") or "").strip()
        if not host or not port:
            continue
        if user and password:
            lines.append(f"{user}:{password}@{host}:{port}")
        else:
            lines.append(f"{host}:{port}")
    return lines


def save_proxies(proxies: list[dict], path: Path = PROXIES_FILE) -> int:
    """Write proxies to a text file (overwrites), one per line."""
    lines = _proxy_lines(proxies)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return len(lines)


def append_proxies(proxies: list[dict], path: Path = PROXIES_FILE) -> int:
    """Append new proxies to the file (thread-safe, de-duplicated). Returns # added.

    Existing lines in proxies.txt are always kept - this only pastes in
    proxies that aren't already in the file.
    """
    lines = _proxy_lines(proxies)
    with _FILE_LOCK:
        data = ""
        if path.exists():
            data = path.read_text(encoding="utf-8", errors="ignore")
        existing = {line.strip() for line in data.splitlines() if line.strip()}
        new_lines = [line for line in lines if line not in existing]
        if new_lines:
            prefix = "\n" if data and not data.endswith("\n") else ""
            with path.open("a", encoding="utf-8") as fh:
                fh.write(prefix + "\n".join(new_lines) + "\n")
        return len(new_lines)


def append_account(email: str, token: str, path: Path = ACCOUNTS_FILE) -> None:
    """Record a created account as `email token` (thread-safe)."""
    with _FILE_LOCK:
        with path.open("a", encoding="utf-8") as fh:
            fh.write(f"{email} {token}\n")


def _parse_token_line(line: str) -> str:
    """Extract a Webshare API token from a plain token or `email token` line."""
    line = line.strip()
    if not line or line.startswith("#"):
        return ""
    return line.split()[-1].split(",")[0].rstrip(":").split(":")[-1].strip()


def load_saved_tokens(path: Path = ACCOUNTS_FILE) -> list[str]:
    """Load de-duplicated API tokens from an accounts/tokens file."""
    if not path.exists():
        return []
    tokens: list[str] = []
    for line in path.read_text(encoding="utf-8", errors="ignore").splitlines():
        token = _parse_token_line(line)
        if token and token not in tokens:
            tokens.append(token)
    return tokens


def _prune_zero_proxy_accounts(
    zero_tokens,
    accounts_path: Path = ACCOUNTS_FILE,
    fetched_path: Path = EMPTYACC_FILE,
) -> int:
    """Move accounts whose token fetched 0 proxies out of accounts.txt.

    Removed `email token` lines are archived (appended, de-duplicated) to
    emptyacc.txt so dead accounts aren't retried on every reuse run. All
    other accounts stay in accounts.txt for their next fetch. The rewrite
    is atomic (temp file + replace), so remaining accounts can never be
    lost/corrupted even on Ctrl+C. Returns how many lines were removed.
    """
    zero = {str(t).strip() for t in zero_tokens if str(t).strip()}
    if not zero or not accounts_path.exists():
        return 0
    with _FILE_LOCK:
                                                                        
        try:
            if not fetched_path.exists() and OLD_FETCHEDACC_FILE.exists() and fetched_path != OLD_FETCHEDACC_FILE:
                import shutil

                shutil.copy2(OLD_FETCHEDACC_FILE, fetched_path)
        except Exception:
            pass
        lines = accounts_path.read_text(encoding="utf-8", errors="ignore").splitlines()
        kept: list[str] = []
        removed: list[str] = []
        for line in lines:
            if line.strip() and _parse_token_line(line) in zero:
                removed.append(line)
            else:
                kept.append(line)
        if not removed:
            return 0
        tmp_path = accounts_path.parent / (accounts_path.name + ".tmp")
        tmp_path.write_text(
            "\n".join(kept) + ("\n" if kept else ""), encoding="utf-8"
        )
        os.replace(tmp_path, accounts_path)
        existing: set[str] = set()
        if fetched_path.exists():
            existing = {
                ln.strip()
                for ln in fetched_path.read_text(encoding="utf-8", errors="ignore").splitlines()
                if ln.strip()
            }
        fresh = [ln for ln in removed if ln.strip() not in existing]
        if fresh:
            prefix = ""
            if fetched_path.exists() and fetched_path.stat().st_size:
                data = fetched_path.read_text(encoding="utf-8", errors="ignore")
                prefix = "\n" if data and not data.endswith("\n") else ""
            with fetched_path.open("a", encoding="utf-8") as fh:
                fh.write(prefix + "\n".join(fresh) + "\n")
        return len(removed)

                                                                                                      
                                                                 
SITEKEY_RE = re.compile(r"\b6[A-Za-z0-9_-]{39}\b")


def fetch_captcha_details(
    siteurl: str, fallback_sitekey: str = WEBSHARE_SITEKEY, proxy_url: str = ""
) -> dict:
    """Fetch the Webshare signup page with requests and extract the captcha sitekey.

    Returns {"sitekey": ..., "siteurl": ...}. Falls back to the configured
    sitekey if the static page HTML doesn't contain it (the signup page is a JS
    app, so the key may only appear after scripts run).
    """
    sitekey = fallback_sitekey
    source = "configured fallback"
    try:
        resp = requests.get(
            siteurl,
            headers={
                "User-Agent": (
                    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/140.0 Safari/537.36"
                ),
                "Accept": "text/html,application/xhtml+xml",
            },
            timeout=REQUEST_TIMEOUT,
            **_proxies_kwarg(proxy_url),
        )
        if resp.status_code == 200 and resp.text:
            match = SITEKEY_RE.search(resp.text)
            if match:
                sitekey = match.group(0)
                source = "fetched from signup page"
    except requests.RequestException as e:
        print(f"[!] Captcha page fetch failed ({e}); using configured sitekey.")
    print(f"[*] Captcha sitekey: {sitekey} ({source})")
    print(f"[*] Captcha site URL: {siteurl}")
    return {"sitekey": sitekey, "siteurl": siteurl}


                                                                               
                                                                                  
                                                                                 
                                                                              
                                                                                  
                                                                    
CAPTCHA_CERT_PEM = """-----BEGIN CERTIFICATE-----
MIIC8jCCAdqgAwIBAgIUSbhoxzeOn59F5Cg8ZuLSLaPwW4UwDQYJKoZIhvcNAQEL
BQAwIDEeMBwGA1UEAwwVZGFzaGJvYXJkLndlYnNoYXJlLmlvMB4XDTI2MTIwNDA2
MzYwNVoXDTM2MTIwMjA2MzYwNVowIDEeMBwGA1UEAwwVZGFzaGJvYXJkLndlYnNo
YXJlLmlvMIIBIjANBgkqhkiG9w0BAQEFAAOCAQ8AMIIBCgKCAQEAiG58UWzDKA1A
faOetEY17MLr9SYq1W0iueUNsIzYp7Rp7ll2KFDKVe6qjegLEUJLl6z4I4I51X/R
auKMMC9wa0vsZugs6pislnvJlIvHzLYFDY+uoH2VvIYR1K65Iil5yGIm3RX6GkA5
3U/JVQpnuELiIdY1DWs3VnW2oCzFMJk2IRfU7Cz2+kJP87d4i6gb3EvUU4pGDyDV
Eo01UqbiAz1U50A+9LuJZzLm0upd3+lknljHnjlIidGJG8qImRjwAve4p4yMIeLC
O4FfmOR6fh5RZN42Vuvg7SvGHMLeF6PLshOCnMaNoRfreK+Q+xBMUum/4FfjD3ZS
6356wdq29wIDAQABoyQwIjAgBgNVHREEGTAXghVkYXNoYm9hcmQud2Vic2hhcmUu
aW8wDQYJKoZIhvcNAQELBQADggEBAHNnf1APLIFYovoxyVYcbSjvd2tTgsfJscAh
dPpqrPWYUu69Dfda734rO9PA9y3LWroeT72RpIwTX7DVc4W7PCdGMdCqAL1SfLWT
OsAxuvR4h/LGdY5/LNVHecIj+kkDy/pN8YiDqTJse/Z6O3YM/Y8QCh3xm2FBDQ48
BozsrOMJ8yitBKxGn+r9aL78oOCPd7hUGOqXK8JISz0QjJlkyl40Wnav00N2d8EQ
AZZIUe/Tzi6ONkxWFAc9xEJVVL8wwjESF8UO23z6jz2szPCicLRVtAb8ITb/hVFR
N15qDsgvuGX5cZvDt416Szn/DcCMIxh7p9VHBiMJQlsRqtb3txk=
-----END CERTIFICATE-----"""
CAPTCHA_KEY_PEM = """-----BEGIN PRIVATE KEY-----
MIIEvQIBADANBgkqhkiG9w0BAQEFAASCBKcwggSjAgEAAoIBAQCIbnxRbMMoDUB9
o560RjXswuv1JirVbSK55Q2wjNintGnuWXYoUMpV7qqN6AsRQkuXrPgjgjnVf9Fq
4owwL3BrS+xm6CzqmKyWe8mUi8fMtgUNj66gfZW8hhHUrrkiKXnIYibdFfoaQDnd
T8lVCme4QuIh1jUNazdWdbagLMUwmTYhF9TsLPb6Qk/zt3iLqBvcS9RTikYPINUS
jTVSpuIDPVTnQD70u4lnMubS6l3f6WSeWMeeOUiJ0YkbyoiZGPAC97injIwh4sI7
gV+Y5Hp+HlFk3jZW6+DtK8Ycwt4Xo8uyE4Kcxo2hF+t4r5D7EExS6b/gV+MPdlLr
fnrB2rb3AgMBAAECggEAK3q6l+CHmX4PrXq1m1I84UWFmU0enYH4bTH4WOmqKlgu
4k0UgOiucxBqvmrTDB8KpD31nqtj7wybGus0Li8QLsG1h1464lDhv9uXdIXPmQfx
OE8wIemkDL7Vc+hzC9YX/6p4JEFawX7ycft5eGamg2ydUJdJtQsUSbOeDhH2jfPu
y6slI44zJstsZn3yHlkbySinR5dKLo3ihjW+xCWwAU4M9aNyZDjVMlaUUDk61U+4
1o4hlFRqXhcA7ozv16xuzARDUcURG1DevC+bqVY+OmuUmT7Dr8U2GYN0iI5j4Yb1
96B7yCtxlUiRyIUSE/EmcQaWj3GpsNNo6Az8bYDJkQKBgQC/N1zMqCJNkvm9FXfN
Nxas18OVJ4+DVpjBEeeL6MPkxglwZAQ18CzM8m/jSsmbldMaYmO5O8rqxO+6J3Lm
38+4Z2aH/SW4+BiIaFFNED62L3h9La7pohlJiLaE0Zba51lb64vlBbkvnL9k2e4Z
XtkkTkMVDOvQadJGvnKz6ahpzQKBgQC2p4TYrOu3Y4aao+Bmd4KTluAmEQHSzc8V
AaYdlkBiw5aCYwSiFmOGaa8mQh8agj3tZWxQtrwkCEdhzIh7vnrHYH/3AhutucLY
tkHMQ9Z7RZR15mTzDU6okV+I+PcOiiYc73ZwQW8oIFB/J47c6g6UthIql7QIOPss
d7FKIrqP0wKBgQCbGGef5Dw2maEROil6/VTaCwQrpfPkvseVylT6CWli1TJww98a
dN2Ruo8AV/fgx4x72RQz+YikFeqwHjE3jI+qbcwfPzhqqGkVsy9Gh4emNCjRt80o
2X8TQt1wK6PlmELFqO9GavcC5GvlfFKAp4sOxJ/qohlfaYXSNcVJopskfQKBgG3N
yxkO6y12EWdJeQ9gbQkYvGtl8fiubP0t3pUOzGoTNpnvuMtQNkiJpBeVzGj9PwlF
3ZWwJO5sY60xbiMl4V2Wb5col0ca0z3AY1HOvlOhApzWAn3y1ASWUB5hvPPqrPrc
IhFd5Nr0gi/Osh2wP0+7HLSqOjpvNuAGnHf65LitAoGAI25P1AD/lBGuicyCfPlC
HHWW4k2JIslbZ6R2Jqbyniq3dnN3BvVIec7FJimQxtetBeINdWLcZ4m4QHTJ7Ae9
jgBiKbjP/0Hk4HQB/wl86hrCSNYNl5kq2d0zcghc22sdZPRxarMzCsKLcCJcIrUw
PFLdPeDeHrZ1DL4F7e85Ikw=
-----END PRIVATE KEY-----"""


def _find_chrome() -> Path | None:
    """Locate the installed Google Chrome executable, or None."""
    import shutil

    candidates: list[Path] = []
    for env in ("ProgramFiles", "ProgramFiles(x86)", "LOCALAPPDATA"):
        base = os.environ.get(env)
        if base:
            candidates.append(Path(base) / "Google" / "Chrome" / "Application" / "chrome.exe")
    found = shutil.which("chrome")
    if found:
        candidates.append(Path(found))
    for chrome in candidates:
        if chrome.is_file():
            return chrome
    return None


def _chrome_launch_args(chrome: Path, url: str, hostname: str) -> list[str]:
    """Chrome args: small window, isolated profile, hostname mapped to 127.0.0.1."""
    import tempfile

    profile = Path(tempfile.gettempdir()) / f"webshare-captcha-chrome-{os.getpid()}-{threading.get_ident() % 100000}"
    profile.mkdir(parents=True, exist_ok=True)
    return [
        str(chrome),
        "--new-window",
        f"--user-data-dir={profile}",
        "--no-first-run",
        "--no-default-browser-check",
        "--ignore-certificate-errors",
        f"--host-resolver-rules=MAP {hostname} 127.0.0.1",
        "--window-size=540,760",
        "--window-position=80,40",
        url,
    ]


def _open_small_chrome(url: str, hostname: str):
    """Open *url* in a new small Chrome window (no automation).

    Returns the Chrome Popen handle when Chrome was launched (so the caller
    can terminate that window after the solve), True for other browsers,
    False on failure.
    """
    import subprocess

    chrome = _find_chrome()
    if chrome is not None:
        return subprocess.Popen(
            _chrome_launch_args(chrome, url, hostname),
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )

    import webbrowser

    return bool(webbrowser.open(url))


def solve_captcha_in_html_tab(
    sitekey: str,
    siteurl: str,
    *,
    timeout: float = CAPTCHA_TAB_TIMEOUT,
) -> str:
    """Show the reCAPTCHA in a small Chrome HTML tab and capture the token.

    No browser automation: a tiny stdlib HTTP server on 127.0.0.1 serves a
    page that renders the reCAPTCHA widget with the Webshare *sitekey*. The
    tab is opened in a small Chrome window. When you solve the captcha, the
    page POSTs the token back to this server; we return it and shut down.
    """
    import json as _json
    import threading
    from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
    from urllib.parse import parse_qs

    result: dict[str, str] = {"token": ""}
    done = threading.Event()
    sitekey_js = _json.dumps(sitekey)
    siteurl_js = _json.dumps(siteurl)

    page_html = f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Solve Captcha - Webshare</title>
<style>
  body {{ font-family: Arial, sans-serif; background:#0f1115; color:#eee;
         display:flex; justify-content:center; padding:28px 16px; margin:0; }}
  .card {{ max-width:480px; width:100%; background:#171a21; border:1px solid #2a2f3a;
          border-radius:12px; padding:22px; box-shadow:0 8px 30px rgba(0,0,0,.4); }}
  h2 {{ margin:0 0 6px; font-size:19px; }}
  p {{ color:#aab; line-height:1.45; margin:6px 0; font-size:14px; }}
  .meta {{ font-size:11px; color:#7f8ba3; word-break:break-all; margin:12px 0 18px;
          background:#10131a; border:1px solid #232836; border-radius:8px; padding:8px 10px; }}
  #captcha {{ display:flex; justify-content:center; margin:14px 0; }}
  #status {{ margin-top:14px; font-weight:600; color:#8fd3ff; min-height:20px; text-align:center; }}
  button {{ width:100%; margin-top:10px; padding:11px 14px; border-radius:8px; border:0;
            background:#2d6cdf; color:#fff; font-size:15px; cursor:pointer; }}
  button:hover {{ background:#3b7bf0; }}
</style>
<script src="https://www.google.com/recaptcha/api.js?onload=onloadCallback&render=explicit" async defer></script>
</head>
<body>
  <div class="card">
    <h2>Solve the captcha to continue</h2>
    <p>Webshare registration needs a reCAPTCHA token. Solve it below &mdash;
       the script continues automatically as soon as you pass.</p>
    <div class="meta">sitekey: {sitekey}<br>siteurl: {siteurl}</div>
    <div id="captcha"></div>
    <button id="continueBtn" onclick="submitToken()">Continue</button>
    <div id="status">Loading captcha...</div>
  </div>
<script>
  var widgetId = null;
  var sent = false;
  function setStatus(msg) {{ document.getElementById('status').textContent = msg; }}
  function onloadCallback() {{
    try {{
      widgetId = grecaptcha.render('captcha', {{
        'sitekey': {sitekey_js},
        'theme': 'dark',
        'callback': function(token) {{ setStatus('Captcha solved. Sending token...'); sendToken(token); }},
        'expired-callback': function() {{ setStatus('Captcha expired, please solve again.'); }},
        'error-callback': function() {{ setStatus('Captcha error, please reload the tab.'); }}
      }});
      setStatus('Please solve the captcha.');
    }} catch (e) {{ setStatus('Render error: ' + e); }}
  }}
  function submitToken() {{
    try {{
      var token = grecaptcha.getResponse(widgetId);
      if (!token) {{ setStatus('Please solve the captcha first.'); return; }}
      sendToken(token);
    }} catch (e) {{ setStatus('Error: ' + e); }}
  }}
  function sendToken(token) {{
    if (sent) return; sent = true;
    fetch('/token', {{
      method: 'POST',
      headers: {{'Content-Type': 'application/json'}},
      body: JSON.stringify({{token: token, sitekey: {sitekey_js}, siteurl: {siteurl_js}}})
    }}).then(function() {{
      document.body.innerHTML = '<div style="font-family:Arial,sans-serif;color:#7ee2a0;'
        + 'background:#0f1115;display:flex;align-items:center;justify-content:center;'
        + 'height:100vh;margin:0;text-align:center"><h2>Captcha captured.<br>'
        + 'Returning to the script, you can close this tab.</h2></div>';
      setTimeout(function() {{ window.close(); }}, 400);
    }}).catch(function(e) {{ sent = false; setStatus('Failed to send token: ' + e); }});
  }}
</script>
</body>
</html>"""

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):              
            if self.path.startswith("/favicon"):
                self.send_response(204)
                self.end_headers()
                return
            body = page_html.encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_POST(self):              
            length = int(self.headers.get("Content-Length", "0") or "0")
            raw = self.rfile.read(length) if length > 0 else b""
            token = ""
            try:
                token = str(_json.loads(raw.decode("utf-8", "replace")).get("token") or "").strip()
            except Exception:
                form = parse_qs(raw.decode("utf-8", "replace"))
                token = (form.get("token", [""])[0] or "").strip()
            if token:
                result["token"] = token
                done.set()
            body = b'{"ok":true}' if token else b'{"ok":false}'
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, fmt, *args):              
            return

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    port = server.server_address[1]
                                                                              
                                                                         
                                                                        
    hostname = urlparse(siteurl).hostname or "dashboard.webshare.io"
    try:
        import ssl as _ssl
        import tempfile as _tempfile

        cert_fd, cert_path = _tempfile.mkstemp(suffix="_captcha_cert.pem")
        key_fd, key_path = _tempfile.mkstemp(suffix="_captcha_key.pem")
        with os.fdopen(cert_fd, "w", encoding="utf-8") as fh:
            fh.write(CAPTCHA_CERT_PEM)
        with os.fdopen(key_fd, "w", encoding="utf-8") as fh:
            fh.write(CAPTCHA_KEY_PEM)
        _ctx = _ssl.SSLContext(_ssl.PROTOCOL_TLS_SERVER)
        _ctx.load_cert_chain(certfile=cert_path, keyfile=key_path)
        server.socket = _ctx.wrap_socket(server.socket, server_side=True)
        url = f"https://{hostname}:{port}/"
    except Exception as e:
        print(f"[!] Local HTTPS setup failed ({e}); falling back to plain HTTP.")
        url = f"http://{hostname}:{port}/"

    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    chrome_proc = None
    try:
        print(f"[*] Opening captcha tab in a small Chrome window: {url}")
        chrome_proc = _open_small_chrome(url, hostname)
        if not chrome_proc:
            print(f"[!] Could not open Chrome automatically. Open this URL manually: {url}")
        print("[i] Solve the captcha in that tab; the script continues automatically.")
        if not done.wait(timeout=timeout):
            raise RuntimeError(
                f"Timed out waiting for the captcha to be solved in the tab ({timeout}s)"
            )
    finally:
                                                                            
                                                                              
        if chrome_proc is not None and hasattr(chrome_proc, "terminate"):
            try:
                chrome_proc.terminate()
            except Exception:
                pass
        try:
            server.shutdown()
        except Exception:
            pass
        try:
            server.server_close()
        except Exception:
            pass
        thread.join(timeout=2)

    token = result["token"].strip()
    if not token:
        raise RuntimeError("Captcha tab submitted, but the token was empty.")
    print("[+] Captcha solved in tab. Token captured; continuing.")
    return token


                                                                
def get_captcha_token(
    sitekey: str, siteurl: str, label: str = "", timeout: float | None = None
) -> str:
    """Solve one captcha (manual tab / NopeCHA / manual override).

    SharedCaptchaProvider reuses the returned token for later accounts and
    only solves again after Webshare rejects it as invalid (see below).
    `timeout` bounds the solve so a stuck tab cannot hang a worker forever.
    """
    if timeout is None:
        timeout = CAPTCHA_TAB_TIMEOUT
    tag = f"[{label}] " if label else ""
    token = RECAPTCHA_TOKEN.strip()
    if token:
        return token
    if CAPTCHA_MODE == "manual":
        print(f"{tag}[*] Opening captcha tab, solve it there...")
        return solve_captcha_in_html_tab(sitekey, siteurl, timeout=timeout)
    if not NOPECHA_API_KEY:
        raise RuntimeError(
            "no captcha source configured (set NOPECHA_API_KEY or CAPTCHA_MODE='manual')"
        )
    solver = NopeCHASolver(api_key=NOPECHA_API_KEY)
    try:
        return solver.solve(
            WEBSHARE_SITEKEY,
            WEBSHARE_SITEURL,
            useragent=NOPECHA_USERAGENT,
            proxy=NOPECHA_PROXY,
            timeout=timeout,
        )
    except NopeChError as e:
        raise RuntimeError(str(e)) from e


class SharedCaptchaProvider:
    """Solve the captcha once, then reuse the same token for every account.

    Only when a registration comes back with an invalid/expired captcha does
    the caller invalidate() the token, and the next get() pops a fresh captcha
    tab. A lock ensures parallel threads share a single solve instead of each
    opening its own tab.
    """

    def __init__(self, sitekey: str, siteurl: str):
        self.sitekey = sitekey
        self.siteurl = siteurl
        self._lock = threading.Lock()
        self._token = ""

    def get(self, label: str = "", timeout: float | None = None) -> str:
        if self._token:
            if label:
                log(label, "CAPTCHA", "Reusing shared captcha token", "33")
            return self._token
        if timeout is None:
            timeout = CAPTCHA_TAB_TIMEOUT
                                                                            
        if not self._lock.acquire(timeout=max(1.0, float(timeout) + 5)):
            raise TimeoutError("captcha solve stuck (another thread is solving) - skipping")
        try:
            if not self._token:
                log(label, "CAPTCHA", "Solving captcha (new tab)...", "33")
                self._token = get_captcha_token(
                    self.sitekey, self.siteurl, label, timeout=timeout
                )
                log(label, "CAPTCHA", f"Token received: {self._token[:20]}...", "33")
            return self._token
        finally:
            self._lock.release()

    def invalidate(self, token: str) -> None:
        """Drop the cached token (only if it's still the cached one)."""
        with self._lock:
            if self._token == token:
                self._token = ""


def _is_captcha_invalid(response_text: str) -> bool:
    """True if a registration error says the captcha token was rejected."""
    text = (response_text or "").lower()
    if "captcha" not in text and "recaptcha" not in text:
        return False
    return any(
        word in text
        for word in (
            "invalid",
            "expired",
            "failed",
            "incorrect",
            "timeout",
            "duplicate",
            "not.a.valid",
        )
    )


def _throttle_wait_seconds(resp) -> int | None:
    """Extract Webshare's throttle wait (seconds) from a 429 response."""
    headers = getattr(resp, "headers", {}) or {}
    retry_after = None
    try:
        retry_after = headers.get("Retry-After") or headers.get("retry-after")
    except AttributeError:
        retry_after = None
    if retry_after:
        try:
            return max(1, int(retry_after))
        except (TypeError, ValueError):
            pass
    text = getattr(resp, "text", "") or ""
    match = re.search(r"available in\s*(\d+)", text, re.I) or re.search(
        r"(\d+)\s*seconds", text, re.I
    )
    return int(match.group(1)) if match else None


class ThrottleGate:
    """Shared pause shared by all registration threads after a Webshare 429.

    Webshare throttles the register endpoint per IP ("Request was throttled.
    Expected available in N seconds"). Instead of every thread hammering it
    (which extends the throttle), the first 429 trips the gate and all
    workers wait here until it clears, then resume automatically.
    """

    def __init__(self):
        self._lock = threading.Lock()
        self._until = 0.0

    def trip(self, seconds: float) -> None:
        with self._lock:
            self._until = max(self._until, time.monotonic() + max(1.0, float(seconds)))

    def wait_turn(self, label: str = "", deadline: float | None = None) -> None:
        announced = False
        while True:
            with self._lock:
                remaining = self._until - time.monotonic()
            if remaining <= 0:
                return
            if deadline is not None and time.monotonic() + remaining > deadline:
                raise TimeoutError(
                    "Webshare throttle wait exceeds account time budget - skipping account"
                )
            if not announced:
                log(
                    label,
                    "THROTTLE",
                    f"Webshare throttle - all threads paused ~{remaining:.0f}s (Ctrl+C to stop)...",
                    "33",
                )
                announced = True
            time.sleep(min(5.0, remaining))


def create_one_account(
    idx: int,
    total: int,
    sitekey: str,
    siteurl: str,
    captcha_provider: SharedCaptchaProvider | None = None,
    throttle_gate: ThrottleGate | None = None,
    proxy_url: str = "",
    proxy_pool: GenProxyPool | None = None,
) -> str:
    """Create + verify one Webshare account (worker). Returns its API token.

    Egress (mail.tm + Webshare) goes through this worker's proxy from
    proxy.txt. On any throttle (mail.tm/Webshare 429) or dead proxy, the
    proxy is marked bad and the worker immediately rotates to the next proxy
    and retries; the shared gate/direct is only a fallback. A per-account
    deadline (ACCOUNT_TIME_BUDGET) caps every wait - an account stuck longer
    than that is skipped cleanly instead of hanging the pipeline. The shared
    captcha token is reused until Webshare rejects it as invalid.
    """
    label = f"{idx}/{total}" if total and total > 0 else f"#{idx}"
    provider = captcha_provider or SharedCaptchaProvider(sitekey, siteurl)
    gate = throttle_gate or ThrottleGate()
    pool = proxy_pool
    if pool is not None and not proxy_url:
        proxy_url = pool.next()
    deadline = time.monotonic() + ACCOUNT_TIME_BUDGET

    def _left() -> float:
        return deadline - time.monotonic()

    def _check(stage: str) -> None:
        if _left() <= 0:
            raise TimeoutError(
                f"skipped: stuck >{ACCOUNT_TIME_BUDGET}s at {stage} (nonstop mode)"
            )

    def _close_quietly(client) -> None:
        try:
            if client is not None:
                client.close()
        except Exception:
            pass

    mail_proxy = proxy_url

    def _rotate(reason: str) -> bool:
        """Switch this worker to the pool's next proxy. True if switched."""
        nonlocal proxy_url, mail_proxy
        if pool is None:
            return False
        nxt = pool.next(exclude=proxy_url)
        if not nxt or nxt == proxy_url:
            return False
        log(
            label,
            "WARN",
            f"{reason} - switching proxy {_proxy_host_label(proxy_url)} -> {_proxy_host_label(nxt)}",
            "33",
        )
        proxy_url = nxt
        mail_proxy = nxt
        return True

    log(label, "START", f"Creating account via {_proxy_host_label(proxy_url)}...", "34")
    mail = None
    try:
                                                                              
        log(label, "MAIL", f"Creating mailbox via {_proxy_host_label(mail_proxy)} (mail.tm -> orvion -> meowmail fallback)...", "35")
        mail, email, proxy_url, mail_proxy, provider_name = _create_mailbox(label, proxy_url, pool, deadline)
        log(label, "MAIL", f"Mailbox via {provider_name}: {email}", "35")

                                                                            
        reg_data = None
        invalid_attempts = 0
        tries = 0
        while True:
            _check("REGISTER")
            gate.wait_turn(label, deadline=deadline)
            _check("REGISTER")
            captcha_token = provider.get(
                label, timeout=max(1.0, min(float(CAPTCHA_TAB_TIMEOUT), _left()))
            )
            tries += 1
            log(label, "REGISTER", f"Registering on Webshare via {_proxy_host_label(proxy_url)} (try {tries})...", "36")
            try:
                reg_resp = requests.post(
                    REGISTER_URL,
                    json={
                        "email": email,
                        "password": WEBSHARE_PASSWORD,
                        "recaptcha": captcha_token,
                        "tos_accepted": True,
                        "marketing_email_accepted": False,
                    },
                    headers={"Accept": "application/json"},
                    timeout=REQUEST_TIMEOUT,
                    **_proxies_kwarg(proxy_url),
                )
            except requests.RequestException as e:
                if pool is not None and proxy_url:
                    pool.mark_bad(proxy_url, 300)
                if _rotate("gen proxy failed"):
                    continue
                if proxy_url:
                    log(label, "WARN", f"Gen proxy failed ({_short(e, 80)}); retrying direct...", "33")
                    proxy_url = ""
                    mail_proxy = ""
                    continue
                raise RuntimeError(f"registration request error: {e}") from e
            if reg_resp.status_code == 200:
                try:
                    reg_data = reg_resp.json()
                except ValueError as e:
                    raise RuntimeError(
                        f"registration returned invalid JSON: {reg_resp.text[:300]}"
                    ) from e
                break
            if reg_resp.status_code == 429:
                wait = _throttle_wait_seconds(reg_resp) or 60
                if pool is not None and proxy_url:
                    pool.mark_bad(proxy_url, wait)
                if _rotate("Webshare throttled (429)"):
                    log(label, "WARN", "Throttled on that proxy - retrying via new proxy...", "33")
                    continue
                gate.trip(wait)
                                                                                 
                provider.invalidate(captcha_token)
                log(
                    label,
                    "WARN",
                    f"Webshare throttled (429) - no alternate proxy, pausing ~{wait}s...",
                    "33",
                )
                continue
            if _is_captcha_invalid(reg_resp.text):
                invalid_attempts += 1
                log(label, "WARN", f"Captcha token invalid/expired: {_short(reg_resp.text, 120)}", "33")
                provider.invalidate(captcha_token)
                if invalid_attempts < 3:
                    log(label, "CAPTCHA", "Will solve a fresh captcha and retry...", "33")
                    continue
                raise RuntimeError(
                    f"captcha token still invalid after {invalid_attempts} attempts: {reg_resp.text[:300]}"
                )
            raise RuntimeError(f"registration failed: {reg_resp.text[:300]}")

        webshare_token = (reg_data or {}).get("token")
        if not webshare_token:
            raise RuntimeError(f"registration response had no token: {reg_data}")
        log(label, "REGISTER", f"Registered - API token {webshare_token[:20]}...", "36")

                                                                               
        _check("VERIFY")
        mail_timeout = max(1.0, min(float(MAIL_TIMEOUT), _left()))
        log(label, "VERIFY", f"Waiting for verification email (up to {mail_timeout:.0f}s)...", "32")

        def _fetch_verification_mail(client):
            msg = client.wait_for_message(from_="webshare", timeout=mail_timeout)
            return msg, client.get_message(msg["id"])

        try:
            message, full_msg = _fetch_verification_mail(mail)
        except requests.RequestException as e:
            if pool is not None and mail_proxy:
                pool.mark_bad(mail_proxy, 300)
            nxt = pool.next(exclude=mail_proxy) if pool is not None else ""
            if nxt:
                log(label, "WARN", f"Mail proxy died polling ({_short(e, 80)}); switching proxy...", "33")
                new_client = _mail_client_with_proxy(mail, nxt)
                _close_quietly(mail)
                mail = new_client
                mail_proxy = nxt
                proxy_url = nxt
            elif mail_proxy:
                log(label, "WARN", f"Mail proxy died polling ({_short(e, 80)}); retrying direct...", "33")
                new_client = _mail_client_with_proxy(mail, "")
                _close_quietly(mail)
                mail = new_client
                mail_proxy = ""
            else:
                raise RuntimeError(f"mail.tm polling failed: {_short(e, 200)}") from e
            message, full_msg = _fetch_verification_mail(mail)

        log(label, "VERIFY", f"Email received: {message.get('subject', '')}", "32")
        text_body, html_body = _message_bodies(full_msg)
        activation_links = find_activation_links(text_body, html_body)
        if not activation_links:
            raise RuntimeError(f"no activation link in email: {text_body[:300]}")

        _check("VERIFY")
        log(label, "VERIFY", "Verifying account...", "32")
        new_token = activate_webshare(activation_links, webshare_token, proxy_url=proxy_url)
        if not new_token:
            raise RuntimeError("activation failed (see log above)")
        webshare_token = new_token

        if activation_status(webshare_token, proxy_url=proxy_url) is False:
            raise RuntimeError("activation succeeded but email still not verified")

        append_account(email, webshare_token)
        log(
            label,
            "DONE",
            f"Verified! {email} | token {webshare_token[:20]}... | saved to accounts.txt",
            "1;32",
        )
        return webshare_token
    finally:
        _close_quietly(mail)

def fetch_proxies_for_token(
    token: str, label: str = "", proxy_url: str = "", proxy_pool: GenProxyPool | None = None
) -> int:
    """Fetch one account's free proxies and append new ones to genproxy.txt.

    On throttle (429) or a dead proxy, rotates to the pool's next proxy and
    retries immediately; direct is the last resort. Returns fetched count.
    """
    pool = proxy_pool
    cur = proxy_url or (pool.next() if pool is not None else "")
    log(label, "PROXY", f"Fetching proxies via {_proxy_host_label(cur)}...", "34")
    proxies = None
    last_err = None
                                                                           
                                                                  
    fetch_deadline = time.monotonic() + 60
    attempt = 0
    while proxies is None:
        attempt += 1
        if attempt > 8 or time.monotonic() >= fetch_deadline:
            break
        try:
            proxies = fetch_webshare_proxies(token, cur)
            break
        except requests.RequestException as e:
            last_err = e
            if pool is not None and cur:
                pool.mark_bad(cur, 300)
            nxt = pool.next(exclude=cur) if pool is not None else ""
            if nxt:
                log(label, "WARN", f"Gen proxy failed ({_short(e, 80)}); switching proxy...", "33")
                cur = nxt
                continue
            if cur:
                log(label, "WARN", f"Gen proxy failed ({_short(e, 80)}); retrying direct...", "33")
                cur = ""
                continue
            raise
        except RuntimeError as e:
            last_err = e
            if "429" not in str(e):
                raise
            match = re.search(r"available in\s*(\d+)", str(e), re.I)
            wait = int(match.group(1)) if match else 60
            if pool is not None and cur:
                pool.mark_bad(cur, wait)
            nxt = pool.next(exclude=cur) if pool is not None else ""
            if nxt:
                log(label, "WARN", "Throttled (429) - switching proxy and retrying...", "33")
                cur = nxt
                continue
            if cur:
                log(label, "WARN", "Throttled (429) - retrying direct...", "33")
                cur = ""
                continue
            raise
    if proxies is None:
        raise RuntimeError(f"proxy fetch failed: {_short(last_err, 160)}")
    added = append_proxies(proxies)
    log(label, "PROXY", f"Added {added} new proxies -> {GENPROXY_FILE.name}", "34")
                                                                          
                                                                            
    return len(proxies)


def parse_args(argv=None):
    parser = argparse.ArgumentParser(
        description="Webshare generator: create accounts via mail.tm + captcha tab, "
        "or reuse a saved API token to fetch proxies only (fast, no captcha)."
    )
    parser.add_argument("--count", type=int, default=1, help="accounts to create, e.g. --count 5 (default 1)")
    parser.add_argument("--threads", type=int, default=3, help="parallel workers (default 3; manual captcha opens one tab per worker)")
    parser.add_argument("--token", default="", help="reuse this Webshare API token: skip captcha/mail, fetch proxies only")
    parser.add_argument("--tokens-file", default="", help="file with API tokens (one per line, or 'email token' lines)")
    parser.add_argument("--reuse-saved", action="store_true", help="reuse tokens saved in accounts.txt from previous runs")
    return parser.parse_args(argv)


def _prompt_int(question: str, default: int, minimum: int, maximum: int | None = None) -> int:
    """Ask for an integer (Enter = default); re-ask on invalid input."""
    while True:
        try:
            raw = input(question).strip()
        except EOFError:
            return default
        if not raw:
            return default
        try:
            value = int(raw)
        except ValueError:
            print("[!] Please enter a number.")
            continue
        if value < minimum or (maximum is not None and value > maximum):
            print(f"[!] Please enter between {minimum} and {maximum}.")
            continue
        return value


def _run_batch(worker_fn, jobs: list[tuple], workers: int) -> list:
    """Run worker_fn(*job) for each job in parallel; return successful results.

    On Ctrl+C (KeyboardInterrupt in the main thread), pending futures are
    cancelled without waiting and the interrupt propagates to the caller.
    """
    ex = ThreadPoolExecutor(max_workers=max(1, workers))
    futures = {ex.submit(worker_fn, *job): job for job in jobs}
    results: list = []
    try:
        for fut in as_completed(futures):
            try:
                results.append(fut.result())
            except Exception as e:
                print(f"{_c('31', '[XX]')} Worker failed: {_short(e, 160)}", flush=True)
    except KeyboardInterrupt:
        ex.shutdown(wait=False, cancel_futures=True)
        raise
    ex.shutdown(wait=True)
    return results


def _run_pipeline(total_accounts, workers, sitekey, siteurl, provider, gate, gen_proxies):
    """Streaming create+fetch pipeline: workers never idle waiting for a batch.

    As soon as one account finishes, its proxy fetch is queued *and* the next
    account creation starts immediately - so one slow account (captcha wait,
    slow email, throttle pause) no longer stalls the whole batch. This was
    the main 'stuck after a few accounts' cause.
    Returns (created_tokens, failures). Ctrl+C cancels pending work at once.
    """
    pool = gen_proxies if isinstance(gen_proxies, GenProxyPool) else GenProxyPool(gen_proxies or [])
    ex = ThreadPoolExecutor(max_workers=max(1, workers))
    pending: dict = {}
    proxy_by_idx: dict[int, str] = {}
    created: list[str] = []
    failures = 0
    next_idx = 1

    def _submit_create(i: int) -> None:
                                                                            
        assigned = pool.next()
        proxy_by_idx[i] = assigned
        fut = ex.submit(create_one_account, i, total_accounts, sitekey, siteurl, provider, gate, assigned, pool)
        pending[fut] = ("create", i)

    def _submit_fetch(tok: str, idx_hint: int) -> None:
                                                                       
                                                                     
        fut = ex.submit(fetch_proxies_for_token, tok, f"new #{len(created)}", proxy_by_idx.get(idx_hint, ""), pool)
        pending[fut] = ("fetch", tok)

    try:
        initial = workers if total_accounts == 0 else min(workers, total_accounts)
        for _ in range(initial):
            _submit_create(next_idx)
            next_idx += 1
        while pending:
            done, _not_done = wait(list(pending), return_when=FIRST_COMPLETED)
            for fut in done:
                kind, key = pending.pop(fut)
                try:
                    result = fut.result()
                except Exception as e:
                    print(f"{_c('31', '[XX]')} Worker failed: {_short(e, 160)}", flush=True)
                    if kind == "create":
                        failures += 1
                else:
                    if kind == "create":
                        created.append(result)
                        _submit_fetch(result, key)
                if kind == "create" and (total_accounts == 0 or next_idx <= total_accounts):
                    _submit_create(next_idx)
                    next_idx += 1
    except KeyboardInterrupt:
        ex.shutdown(wait=False, cancel_futures=True)
        raise
    ex.shutdown(wait=True)
    return created, failures


def run_interactive(threads: int, total_accounts: int = 0) -> int:
    """Streaming generation until `total_accounts` attempted (0 = Ctrl+C stops).

    One shared captcha token is reused for all accounts; a fresh captcha tab
    is solved only when Webshare rejects the token as invalid. New proxies
    are appended to genproxy.txt (existing lines always kept) and saved as
    each account finishes, so Ctrl+C never loses finished work. Account
    tokens are likewise saved to accounts.txt as each account verifies.
    """
    gen_proxies = load_input_proxies()
    if RECAPTCHA_TOKEN.strip():
        print("[!] Warning: fixed RECAPTCHA_TOKEN is single-use; "
              "after the first account the loop will fail - use manual captcha mode.")
        details = {"sitekey": WEBSHARE_SITEKEY, "siteurl": WEBSHARE_SITEURL}
    else:
        details = fetch_captcha_details(
            WEBSHARE_SITEURL,
            WEBSHARE_SITEKEY,
            proxy_url=gen_proxies[0] if gen_proxies else "",
        )
    sitekey, siteurl = details["sitekey"], details["siteurl"]

    provider = SharedCaptchaProvider(sitekey, siteurl)
    gate = ThrottleGate()
    goal = f"{total_accounts}" if total_accounts else "unlimited (Ctrl+C to stop)"
    log("", "START", f"{goal} account(s) with {threads} thread(s)", "34")
    log("", "CAPTCHA", "One shared token reused; fresh tab only if Webshare says invalid", "33")
    log("", "PROXY", f"New proxies appended to {GENPROXY_FILE.name} (existing lines kept)", "34")
    print(_c("90", "Press Ctrl+C anytime to stop (finished batches are already saved)."), flush=True)

    created_count = 0
    failed = 0
    try:
        created_tokens, failed = _run_pipeline(
            total_accounts, threads, sitekey, siteurl, provider, gate, gen_proxies
        )
        created_count = len(created_tokens)
    except KeyboardInterrupt:
        print("\n[!] Ctrl+C pressed - stopping...", flush=True)

    log("", "DONE", f"Session stopped | created {created_count} account(s) ({failed} failed)", "1;32")
    log("", "PROXY", f"All proxies saved in {GENPROXY_FILE}", "34")
    print(f"Account tokens saved in {ACCOUNTS_FILE} (reuse anytime: py -3 main.py --reuse-saved)", flush=True)
    return 0


def _set_console_title(title: str) -> None:
    if os.name == "nt":
        try:
            import ctypes
            ctypes.windll.kernel32.SetConsoleTitleW(title)
            return
        except Exception:
            pass
    sys.stdout.write(f"\033]0;{title}\007")
    sys.stdout.flush()


def main(argv=None) -> int:
    _set_console_title("Avnish | Webshare Gen")
    print(
        r"""
 __        __   _         _                      ____            
 \ \      / /__| |__  ___| |__   __ _ _ __ ___  / ___| ___ _ __  
  \ \ /\ / / _ \ '_ \/ __| '_ \ / _` | '__/ _ \| |  _ / _ \ '_ \ 
   \ V  V /  __/ |_) \__ \ | | | (_| | | |  __/| |_| |  __/ | | |
    \_/\_/ \___|_.__/|___/_| |_|\__,_|_|  \___| \____|\___|_| |_|
                                                                 
  by Avnish7567
  GitHub  : https://github.com/avnish7567
  Discord : https://discord.gg/vMyeqaewnC
"""
    )
    args = parse_args(argv)
    _migrate_old_proxies_file()

                                                                              
                                                                          
                                                                                  
    if argv is None and len(sys.argv) <= 1 and sys.stdin.isatty():
        try:
            accounts = _prompt_int(
                "How many accounts do you want to generate? [5] "
                "(0 = unlimited until Ctrl+C): ",
                default=5,
                minimum=0,
                maximum=100000,
            )
            threads = _prompt_int("How many threads? [3]: ", default=3, minimum=1, maximum=20)
        except KeyboardInterrupt:
            print("\n[!] Cancelled.")
            return 130
        return run_interactive(threads, accounts)

    count = max(1, args.count)

                                                                                  
    tokens: list[str] = []
    if args.token.strip():
        tokens = [args.token.strip()]
    elif args.tokens_file:
        tokens = load_saved_tokens(Path(args.tokens_file))
    elif args.reuse_saved:
        tokens = load_saved_tokens(ACCOUNTS_FILE)
    elif WEBSHARE_API_TOKEN.strip():
        tokens = [WEBSHARE_API_TOKEN.strip()]

    if tokens:
        workers = max(1, min(args.threads, len(tokens)))
        gen_proxies = load_input_proxies()
        proxy_pool = GenProxyPool(gen_proxies)
        log(
            "",
            "START",
            f"Reusing {len(tokens)} token(s) with {workers} thread(s) - fast mode (no captcha/registration)",
            "34",
        )
        ok = 0
        ex = ThreadPoolExecutor(max_workers=workers)
        try:
            futures = {
                ex.submit(
                    fetch_proxies_for_token,
                    tok,
                    f"token {i + 1}/{len(tokens)}",
                    proxy_pool.next(),
                    proxy_pool,
                ): tok
                for i, tok in enumerate(tokens)
            }
            for fut in as_completed(futures):
                tok = futures[fut]
                try:
                    fetched = fut.result()
                    ok += 1
                    if fetched == 0:
                                                                           
                                                                             
                                                                         
                        removed = _prune_zero_proxy_accounts([tok])
                        if removed:
                            log(
                                "",
                                "WARN",
                                f"Token {tok[:8]}... fetched 0 proxies - shifted to {EMPTYACC_FILE.name}",
                                "33",
                            )
                        else:
                            log("", "WARN", f"Token {tok[:8]}... fetched 0 proxies (not in accounts.txt)", "33")
                except Exception as e:
                    print(f"{_c('31', '[XX]')} Token fetch failed: {_short(e, 160)}", flush=True)
        except KeyboardInterrupt:
            ex.shutdown(wait=False, cancel_futures=True)
            print("\n[!] Ctrl+C pressed - stopping (remaining accounts kept in accounts.txt)...", flush=True)
            return 130
        ex.shutdown(wait=True)
        log("", "DONE", f"{ok}/{len(tokens)} tokens fetched | proxies -> {GENPROXY_FILE.name} | empty accounts -> {EMPTYACC_FILE.name}", "1;32")
        return 0 if ok else 1

                                                      
    gen_proxies = load_input_proxies()
    if RECAPTCHA_TOKEN.strip():
        if count > 1:
            print("[!] Warning: a fixed RECAPTCHA_TOKEN is single-use; "
                  "extra parallel accounts will likely fail. Use manual/NopeCHA mode for --count > 1.")
        details = {"sitekey": WEBSHARE_SITEKEY, "siteurl": WEBSHARE_SITEURL}
    else:
        details = fetch_captcha_details(
            WEBSHARE_SITEURL,
            WEBSHARE_SITEKEY,
            proxy_url=gen_proxies[0] if gen_proxies else "",
        )
    sitekey, siteurl = details["sitekey"], details["siteurl"]

    workers = max(1, min(args.threads, count))
    if count > 1:
        log(
            "",
            "START",
            f"Creating {count} accounts with {workers} thread(s) - shared captcha token reused (re-solved only if invalid)",
            "34",
        )

    captcha_provider = SharedCaptchaProvider(sitekey, siteurl)
    throttle_gate = ThrottleGate()
    try:
        created_tokens, failures = _run_pipeline(
            count, workers, sitekey, siteurl, captcha_provider, throttle_gate, gen_proxies
        )
    except KeyboardInterrupt:
        print("\n[!] Ctrl+C pressed - stopping...")
        return 130

    if not created_tokens:
        print("[!] No accounts were created.")
        return 1

    log("", "DONE", f"Created {len(created_tokens)}/{count} account(s) ({failures} failed) | proxies -> {GENPROXY_FILE.name}", "1;32")
    print(f"Account tokens saved: {ACCOUNTS_FILE}", flush=True)
    print("Tip (fast, no captcha): reuse those tokens in later runs with  py -3 main.py --reuse-saved", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())

