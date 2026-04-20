# LinkedIn profile monitor

Checks [tali-goshen](https://www.linkedin.com/in/tali-goshen/)'s LinkedIn
activity daily and emails `shahar135@gmail.com` when a new post appears.

Runs as a GitHub Actions cron (09:00 UTC). State (seen post IDs) is committed
back to the repo in `state.json`, so you only get notified on genuinely new
posts.

## One-time setup

LinkedIn blocks unauthenticated scraping. You need to supply a session cookie
and Gmail SMTP credentials as repository secrets.

### 1. Get your `li_at` cookie

1. Log in to linkedin.com in a browser.
2. Open DevTools → Application → Cookies → `https://www.linkedin.com`.
3. Copy the value of the `li_at` cookie.

### 2. Create a Gmail app password

1. Enable 2-step verification on the sending Google account.
2. Visit <https://myaccount.google.com/apppasswords>, create one for "Mail".

### 3. Add secrets in GitHub

Repo → Settings → Secrets and variables → Actions → **New repository secret**:

| Name             | Value                              |
| ---------------- | ---------------------------------- |
| `LINKEDIN_LI_AT` | the `li_at` cookie from step 1     |
| `SMTP_USER`      | the Gmail address doing the sending|
| `SMTP_PASS`      | the Gmail app password from step 2 |

Optional repository **variables** (Settings → Variables → Actions) if you want
to change the defaults without editing the workflow:

| Name          | Default                                       |
| ------------- | --------------------------------------------- |
| `TO_EMAIL`    | `shahar135@gmail.com`                         |
| `PROFILE_URL` | `https://www.linkedin.com/in/tali-goshen/`    |

### 4. Kick it off

- Actions tab → **Daily LinkedIn monitor** → **Run workflow**.
- The first run seeds `state.json` with current posts and does **not** send an
  email. Every subsequent run emails only when new activity ids appear.

## Maintenance

- `li_at` cookies expire every ~1 year (or when you log out). If the job fails
  with `The li_at cookie is likely expired`, refresh the secret.
- Re-run locally: `LINKEDIN_LI_AT=... SMTP_USER=... SMTP_PASS=... TO_EMAIL=... python monitor.py`.

## Note on LinkedIn ToS

Scraping LinkedIn violates their ToS. Use responsibly, only on profiles you're
entitled to monitor, and at a low rate (daily is fine).
