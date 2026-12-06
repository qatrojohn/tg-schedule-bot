# Team Schedule Bot · 1.3.0

[Инструкция на русском](README.ru.md)

A self-hosted Telegram bot for one team. Members select the roles they can fill, when they are available and which shifts they prefer. The administrator receives an Excel workbook and fills in the final assignments. Each installation uses its own bot token, administrator and database.

## First launch with Docker Compose

Use a Linux host with Docker Engine, the Compose plugin and outbound HTTPS access for the image build and Telegram. Unpack the files into a dedicated directory and open a terminal there. The directory should contain `compose.yaml` and `team_bot/`.

1. Open the official **@BotFather** in Telegram, send `/newbot` and copy the token it issues.
2. Create the private configuration file. Then edit `.env`, set `BOT_TOKEN` to that token and `ADMIN_ID` to **your own numeric Telegram user ID**. Set `BOT_TZ` to an IANA time zone if your team schedules in local time. The default is UTC.

   ```bash
   (umask 077 && cp -n .env.example .env)
   ```

   If you need your own ID before the first launch, use Telegram Desktop’s account data export, select account information and JSON, and read `personal_information.user_id` in `result.json`. Keep that export outside the project. [Telegram export schema](https://core.telegram.org/import-export#personalinformation)

3. Build and start the bot. Check the service and its latest messages.

   ```bash
   docker compose up -d --build bot
   docker compose ps
   docker compose logs --tail=30 bot
   ```

4. Open your new bot in a private Telegram chat, tap **Start**, then send `/admin`. Only the configured user ID can open this menu. Startup requires both credentials. Keep one running polling process per bot token.

English is the default. **/admin → 🌐 Language → Русский** changes the language for the whole team, including new messages and Excel reports. To switch back, choose **🌐 Язык → English**. The setting survives a restart. The invitation text can be edited separately in each language.

## Run a survey

1. Ask members to open the bot privately, tap **Start** and send `/id`. Under **Team members → Add members**, enter each ID and display name, one person per line. Add the team’s roles under **Team roles**.
2. Select **Prepare a survey**, choose the roles, then add dates and shifts. For example, enter `2027-01-09 | Morning`. Select a shift to change the roles it needs. Under **Next → Send options** choose **Send now** or set a future send time and confirm **Schedule survey**.
3. Members select roles, available shifts and preferred shifts. Preferences are limited to the shifts selected as available. An empty availability selection completes the response. Members can resume an unfinished response with `/polls`.
4. The preparation reminder prompts the administrator to plan a survey. The send time starts a confirmed survey. The response check sends the administrator the names of people who have and have not finished, if replies are outstanding. The same survey stays open for late replies. Each timer supports weekly or one-time settings.
5. When everyone finishes, the bot sends the administrator an `.xlsx` attachment. Each shift has a block with roles, available members, preferences and a blank **Final assignment** column. Members with no availability are listed at the end. To download it again, open the completed survey under **My surveys → Get Excel again**.

## Data and updates

The bot stores members, answers, schedules, language and pending deliveries in SQLite. Compose mounts its named `bot_data` volume at `/app/data`. The database file is `team.sqlite3`. The Excel workbook is generated in memory and sent in Telegram.

To update a Compose installation, stop the service with `docker compose stop bot` and back up the data volume and local `.env` privately. Unpack the new release in a separate folder. In the existing project directory, replace `team_bot/`, `requirements.txt`, `Dockerfile`, `.dockerignore` and `compose.yaml` with their new copies. Keep your local `.env` and the same Compose project name and data volume. Rebuild with `docker compose up -d --build --force-recreate bot`. The `-v` option of `docker compose down` deletes the volume.

The included setup utility, `python3 -m team_bot.configure`, can also manage a local `.env` on Linux. It verifies a changed token against Telegram. For an upgrade from 1.0 or 1.1, run it before rotating the old token so it can record the previous bot ID. Members must open the new bot when switching Telegram bot accounts.

## Run and test directly from source

Use Linux with Python 3.12 and venv support. From the repository root, create an isolated environment and install the dependencies. Then run the offline tests. They use temporary databases, synthetic IDs and a simulated Telegram transport.

```bash
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m unittest discover -s tests -v
```

For a direct launch, first complete the local `.env` as described above. In a POSIX shell, load your own configuration and run the entry point. Python reads the process environment. Local data defaults to `./data` and you can override it with `BOT_DATA`.

```bash
set -a
. ./.env
set +a
.venv/bin/python -m team_bot
```

HTTPX provides the Telegram HTTP client, openpyxl writes Excel files, and tzdata provides time zone data. The installer retrieves these packages separately with their own licenses.

## License

Copyright © 2026 Sergey Shapoval (qatrojohn). Distributed under the [MIT License](LICENSE).
