# Grenzen und Eigenheiten

## Inoffizielle Schnittstelle

Garmin bietet für private Nutzer keine offizielle API zum Anlegen von Workouts. Die Skripte nutzen die
Open-Source-Bibliothek [garminconnect](https://github.com/cyberjunky/python-garminconnect), die die Web-Schnittstelle
von Garmin Connect anspricht. Folgen:

- Garmin kann sie jederzeit ändern, dann scheitern Login oder Upload, bis die Bibliothek nachzieht. Die Version ist in
  `requirements.txt` festgelegt. Bei Problemen zuerst eine neuere Version von `garminconnect` versuchen.
- Zu viele Anfragen in kurzer Zeit können eine Sperre auslösen (HTTP 429). Die Skripte fragen nur das Nötige ab.
- Die Anmeldung läuft mit deinem Garmin-Konto. Tokens liegen lokal im Token-Ordner, das Passwort wird nicht gespeichert.

## Was die Uhr kann

- **Kalender und „Meine Trainings“ sind getrennt.** Die Uhr lädt geplante Trainings für etwa die nächsten 4 Wochen in
  einen eigenen Kalenderbereich. „Meine Trainings“ (gespeicherte Workouts) hat je nach Modell nur etwa 24 Plätze, der
  Kalender braucht diese Plätze nicht.
- **Geänderte Workouts** holt die Uhr nur über einen **neuen Termin** nach, ein Update in Connect allein reicht nicht.
  `garmin_upload.py --planen` setzt die Termine dafür selbst neu.
- **Reihenfolge am Tag** = Reihenfolge des Einplanens. Das Skript plant Tag für Tag in der Reihenfolge der Plan-Datei.
- **Puls-Ziele steuern keinen Smart-Trainer.** Für den ERG-Modus (Watt-Vorgabe) bräuchte es Watt-Ziele, die das
  Plan-Format noch nicht hat. Puls-Ziele erzeugen Hinweise auf der Uhr, den Widerstand stellt man selbst ein.
- **Keine Indoor-Rad-Sportart für Workouts:** Garmin kennt für Workouts nur „Radfahren“. Drinnen oder draußen wählt
  man beim Start auf der Uhr.
- **Wiederholungen zählen:** Bei Übungen mit Körpergewicht zählt die Uhr Wiederholungen oft ungenau. Werte aus dem
  Training nicht ungeprüft auswerten.
- **Textlängen:** Beschreibung höchstens 1000 Zeichen, Schritt-Notiz 500 (der Konverter warnt, Garmin kürzt).

## Was die Skripte nicht tun

- Sie prüfen nicht, ob ein Plan für dich sinnvoll oder sicher ist.
- Der Konverter versteht nur die beschriebene ICS-Schreibweise ([ics-format.md](ics-format.md)), keinen beliebigen Text.
- Den Tageszustand (z. B. Schmerz heute) entscheiden sie nie. Solche Bedingungen stehen vorn in der Notiz.
- Mitteilungen bei Fehlern im täglichen Lauf gibt es nur auf macOS. Auf anderen Systemen steht der Fehler nur im Log.
