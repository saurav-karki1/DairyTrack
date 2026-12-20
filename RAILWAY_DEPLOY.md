# Railway Demo Deployment Guide — DairyTrack

This guide walks through deploying DairyTrack for a temporary public demonstration on **Railway** using Django + MySQL.

## Why PyMySQL Instead of `mysqlclient`?

`AGENTS.md` originally listed `mysqlclient` (`2.3.2`) for local development. For deployment compatibility, this repository switches to **PyMySQL (`1.1.2`)** (registered via `pymysql.install_as_MySQLdb()` in `config/__init__.py` and imported in `sql/create_tables.py`). Railway build containers may not include the native C MySQL client development libraries required to compile `mysqlclient` from source, whereas PyMySQL is pure Python and installs reliably everywhere. Production HTTP serving uses **gunicorn (`23.0.0`)**.

---

## Step-by-Step Deployment

1. **Push to GitHub**
   - Ensure the latest commit (including `railway.toml`, `requirements.txt`, `config/__init__.py`, `config/settings.py`, and `sql/create_tables.py`) is pushed to `https://github.com/saurav-karki1/DairyTrack`.

2. **Create a Railway Project from GitHub**
   - Log in to [Railway](https://railway.app/).
   - Click **New Project** -> **Deploy from GitHub repo** -> select **`DairyTrack`**.

3. **Add a MySQL Database Service**
   - Inside the same Railway project canvas, click **+ New** -> **Database** -> **MySQL**.

4. **Configure Web Service Variables**
   - Click your **DairyTrack** web service -> open the **Variables** tab and add:

     ```env
     DEBUG=False
     SECRET_KEY=<new long random value generated manually; never reuse the settings.py fallback>
     DB_NAME=${{MySQL.MYSQLDATABASE}}
     DB_USER=${{MySQL.MYSQLUSER}}
     DB_PASSWORD=${{MySQL.MYSQLPASSWORD}}
     DB_HOST=${{MySQL.MYSQLHOST}}
     DB_PORT=${{MySQL.MYSQLPORT}}
     SEED_DEMO_DATA=true
     DEMO_ADMIN_EMAIL=demo@dairytrack.local
     DEMO_ADMIN_PASSWORD=<strong password you choose yourself; Railway only>
     ```

   - **Note:** Replace `MySQL` in `${{MySQL.*}}` with the exact name of your database service if Railway names it differently.
   - The three `SEED_DEMO_DATA` / `DEMO_ADMIN_*` variables make the first
     deploy seed a demo cooperative (6 farmers, a week of milk collections
     and quality tests, partial payments) so the site does not open empty.
     `DEMO_ADMIN_EMAIL` / `DEMO_ADMIN_PASSWORD` become the demo login; the
     password lives only in Railway, never in GitHub. Seeding skips itself
     on redeploys once the demo admin exists.
   - Generate a fresh random `SECRET_KEY` locally (for example, using Python's `secrets.token_urlsafe(50)`) and paste it directly into Railway. Never reuse the fallback value in `config/settings.py`.

5. **Redeploy**
   - Trigger a redeploy of the DairyTrack web service after saving variables.
   - `railway.toml` runs pre-deploy commands automatically in order:
     1. `python manage.py migrate --noinput` (creates Django framework tables)
     2. `python sql/create_tables.py` (idempotently creates the 9 DairyTrack business tables)
     3. `python sql/seed_demo.py` (seeds demo data only if `SEED_DEMO_DATA=true`)
   - Then it runs `collectstatic --noinput` and starts `gunicorn`.

6. **Generate the Public Domain**
   - Go to the DairyTrack web service -> **Settings** -> **Networking** -> **Generate Domain**.
   - Railway injects `RAILWAY_PUBLIC_DOMAIN`, which `config/settings.py` automatically trusts for both `ALLOWED_HOSTS` and `CSRF_TRUSTED_ORIGINS`.

7. **Log In to the Demo Cooperative**
   - Open the generated `https://<your-domain>/` URL in a browser.
   - Log in with `DEMO_ADMIN_EMAIL` and the `DEMO_ADMIN_PASSWORD` you set in
     Railway. The demo cooperative, farmers, collections, and payments are
     already seeded. (You can still use `/register/` to create another
     cooperative if you want to show registration.)

---

## Important Notes

- **Cold Starts / Sleeping:** Free or trial Railway services may sleep when idle. Open the live URL a minute before presenting so it wakes up cleanly.
- **Fresh Database:** The hosted Railway MySQL database starts empty and your local MySQL data is **not** copied automatically; the demo seed above fills it with sample data instead.
- **Secrets Hygiene:** Never commit `.env`, passwords, API tokens, or real `SECRET_KEY` values to GitHub.
- **Driver Exception:** PyMySQL (`1.1.2`) replaces `mysqlclient` (`2.3.2`) for pure-Python Railway install compatibility (documented above as the planned exception to `AGENTS.md`).
