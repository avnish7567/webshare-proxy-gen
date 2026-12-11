# Webshare Proxy Generator & Auto-Registration Bot (Python)

<p align="center">
  <a href="https://github.com/avnish7567">
    <img src="https://img.shields.io/badge/Author-avnish7567-blue?style=for-the-badge&logo=github" alt="Author: avnish7567" />
  </a>
  <img src="https://img.shields.io/badge/Python-3.9%2B-3776AB?style=for-the-badge&logo=python&logoColor=white" alt="Python 3.9+" />
  <img src="https://img.shields.io/badge/Requests-Only-success?style=for-the-badge" alt="Requests Only" />
  <img src="https://img.shields.io/badge/Webshare-API%20v2-orange?style=for-the-badge" alt="Webshare API v2" />
</p>

An open-source, lightweight **Webshare proxy generator** and **automated account registration tool** written in Python. Built with pure `requests` (no Playwright, no Selenium, no headless browser overhead), it automates temporary email verification, Webshare API v2 registration, and free HTTP/SOCKS5 proxy extraction.

---

## 📸 Preview

![Webshare Gen Preview](assets/preview.png)

---

## ✨ Key Features

- **100% Request & API-Driven:** Fast, lightweight Python `requests` implementation without heavy browser automation dependencies.
- **Multi-Provider Temp Mail Fallback:** Automatically rotates between `mail.tm`, `orvionx.tech`, and `meowmail.in` to bypass single-provider rate limits (`429 Too Many Requests`).
- **One-Time Captcha Solve & Auto-Bypass:** Solve the reCAPTCHA just once and `SharedCaptchaProvider` automatically reuses the token to bypass subsequent captchas across accounts (only re-solving if Webshare rejects it).
- **Local Captcha Tab:** Opens a minimal local `127.0.0.1` HTML tab in Chrome with the reCAPTCHA widget and posts the solved token back automatically.
- **Multi-Threaded Proxy Generation:** Run concurrent account creation workers with `--threads` for faster proxy harvesting.
- **Smart Proxy Rotation & Output Management:**
  - Reads input generation proxies from `data/proxy.txt` and rotates automatically on dead or throttled proxies.
  - Appends newly fetched Webshare proxies to `data/genproxy.txt` without overwriting existing proxies.
  - Saves verified account credentials and API tokens to `data/accounts.txt`.
- **API Token Reuse:** Skip captcha and registration by reusing saved Webshare API tokens (`--reuse-saved`, `--token`, or `--tokens-file`).

---
# Note : Webshare banned mail.tm domain , replace it with any mail service (I'll change it soon)
---
## 📁 Project Structure

```text
.
├── data/
│   ├── proxy.example.txt   # Template for input generation proxies
│   ├── proxy.txt           # (Ignored by git) Input proxies for registration
│   ├── genproxy.txt        # (Ignored by git) Output file for fetched Webshare proxies
│   ├── accounts.txt        # (Ignored by git) Saved verified accounts & API tokens
│   └── emptyacc.txt        # (Ignored by git) Archived accounts with 0 proxies
├── .gitignore
├── main.py                 # Core Webshare proxy generator script
├── README.md
└── requirements.txt
```

---

## 🚀 Quick Start & Installation

### 1. Clone the Repository

```bash
git clone https://github.com/avnish7567/webshare-proxy-gen.git
cd webshare-proxy-gen
```

### 2. Install Python Dependencies

```bash
pip install -r requirements.txt
```

### 3. (Optional) Configure Input Proxies

Copy the example file if you want to route registration requests through your own proxies:

```bash
cp data/proxy.example.txt data/proxy.txt
```

Add one proxy per line in `data/proxy.txt` (`ip:port`, `ip:port:user:pass`, or `http://user:pass@ip:port`).

---

## 💻 Usage Examples

### Generate New Webshare Accounts & Proxies

```bash
# Create 1 account and fetch proxies (default)
python main.py

# Create 5 accounts using 3 parallel worker threads
python main.py --count 5 --threads 3
```

### Reuse Saved Webshare API Tokens

```bash
# Reuse all tokens saved in data/accounts.txt
python main.py --reuse-saved

# Reuse a single Webshare API token
python main.py --token YOUR_WEBSHARE_API_TOKEN

# Reuse tokens from a custom file
python main.py --tokens-file path/to/tokens.txt
```

---

## ⚙️ Configuration

Customize default settings at the top of [`main.py`](main.py):

| Variable | Description | Default |
| :--- | :--- | :--- |
| `CAPTCHA_MODE` | Captcha solving mode (`"manual"` local Chrome tab) | `"manual"` |
| `MAIL_PROVIDER_ORDER` | Temp mail fallback order | `["mailtm", "orvion", "meowmail"]` |
| `WEBSHARE_PASSWORD` | Password used for newly registered accounts | `"YourSecurePass_2026!"` |
| `ACCOUNT_TIME_BUDGET` | Max seconds per account before skipping | `300` |

---

## ❓ Frequently Asked Questions (FAQ)

**Does this Webshare proxy generator require Selenium or Playwright?**
No. It uses Python `requests` directly against Webshare API v2 and temporary email APIs, making it much faster and lighter than browser-based bots.

**What happens if `mail.tm` rate-limits my requests?**
The script automatically falls back to `orvionx.tech` and `meowmail.in` so account creation continues without manual intervention.

**Where are the generated proxies saved?**
All newly fetched Webshare proxies are appended to `data/genproxy.txt`, and verified account tokens are saved to `data/accounts.txt`.

---

## 🏷️ Topics & Keywords

`webshare-proxy-generator` · `webshare-auto-register` · `free-proxy-generator` · `python-proxy-bot` · `temp-mail-automation` · `mail-tm-api` · `proxy-scraper` · `requests-only`

---

## 👥 Join Our Community

Need help or want to contribute? [🔗 https://discord.gg/lunaboosts](https://discord.gg/vMyeqaewnC)

---

## ☕ Support Development

If you find this bot helpful, consider supporting us:

- **LTC:** `LhGiZyEi3ZhBitBikQiWh5hnxuu2d8y3MW`
- **Shop** : https://luna-boosts.mysellauth.com/
---

## ⚠️ Disclaimer

This project is intended for educational and concept demonstration purposes only. Ensure you comply with Webshare's Terms of Service and applicable laws when using this tool.

---

<p align="center">
  Made with ❤️ by <a href="https://github.com/avnish7567"><strong>avnish7567</strong></a>
</p>
