# Security and privacy

*Deutsch: siehe unten.*

## Garmin login tokens

- After the first login, tokens are stored in `~/.garminconnect-trainingsplan` (setting `token`, folder mode 0700).
  **They work like your password:** anyone with them can access your Garmin account. Never commit, share or upload
  them.
- If you suspect they leaked: delete the folder and change your Garmin password.
- The password itself is never stored. `GARMIN_EMAIL`/`GARMIN_PASSWORD` as environment variables are convenient but
  end up in shell history and the process environment; prefer the interactive prompt.

## Health data

`garmin_tageswerte.py` downloads health data from your account (resting heart rate, HRV, sleep, weight, body fat …)
and stores it **unencrypted** on your computer (TSV, CSV diaries, PNG charts). Nothing is sent anywhere except the
requests to Garmin. Keep your data folder out of public cloud folders and out of any git repository.

## Reporting a vulnerability

Please report security problems privately via GitHub
([Security → Report a vulnerability](https://github.com/hoerenlernen/garmin-trainingsplan/security/advisories/new)),
not in a public issue. Do not post tokens, e-mail addresses or health data in issues.

---

# Sicherheit und Datenschutz

- **Tokens** in `~/.garminconnect-trainingsplan` wirken wie dein Passwort: nie committen oder weitergeben. Bei
  Verdacht Ordner löschen und das Garmin-Passwort ändern. Das Passwort selbst wird nie gespeichert;
  `GARMIN_PASSWORD` als Umgebungsvariable landet in Shell-History und Prozessumgebung.
- **Gesundheitsdaten** aus `garmin_tageswerte.py` liegen unverschlüsselt in deinem Tagebuch-Ordner. Außer den Anfragen
  an Garmin geht nichts nach außen. Den Ordner nicht in öffentliche Cloud-Ordner oder Repos legen.
- **Sicherheitslücken** bitte privat über GitHub melden (Security → Report a vulnerability), nicht als Issue.
