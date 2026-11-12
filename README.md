# School Management for Odoo 17

A school ERP built as a set of Odoo 17 addons: students, classes, exams,
report cards, fees, admissions, transport, clinic, library, activities, trips,
legal cases and a parent portal.

Module details and change history:
[custom_addons/SCHOOL_MANAGEMENT_README.md](custom_addons/SCHOOL_MANAGEMENT_README.md).

**Contents:**
[Modules](#modules) ·
[Repository layout](#repository-layout) ·
[Run with Docker](#run-with-docker) ·
[Run the tests](#run-the-tests) ·
[Local development without Docker](#local-development-without-docker) ·
[Admission AI](#admission-ai-ollama) ·
[Git workflow](#git-workflow) ·
[Troubleshooting](#troubleshooting)

---

## Modules

| Module | What it does | Needs (besides Odoo core) |
|---|---|---|
| `school_management` | Schools, academic years, grade levels, subjects, classes, teachers, students, parents, exams and results, attendance, timetables, parent requests | contacts, hr, product, account |
| `school_management_academics` | Terms, grade scales, weighted gradebook, report cards (PDF), promotion, enrollment history, homework, behavior | sale_management |
| `school_management_accounting` | Fee structures, student fees via sales orders and payment terms, bus routes and applications | sale, account, fleet |
| `school_management_transport` | Daily bus runs, boarding check-in, parent alerts, authorized pickup, GPS positions | accounting module, hr |
| `school_management_activities` | Sports teams, clubs, after-school programs: registration with waitlist, sessions, competitions | sale_management, portal, website, hr |
| `school_management_admission` | Admission applications, fees, waitlist, refunds | sale_management, **sale_subscription (Enterprise)** |
| `school_management_admission_ai` | Fill admission student lines from uploaded documents using a local AI (Ollama) | admission module, Ollama, tesseract |
| `school_management_clinic` | Medical profiles, doctors, visits, medical stock consumption | hr, stock |
| `school_management_library` | Catalog, copies, borrowing, fines | mail |
| `school_management_legal` | Disciplinary / legal cases | mail |
| `school_management_portal` | Parent portal: exams, results, attendance, clinic, requests | portal, website |
| `school_management_trips` | Class trips, parent portal signup, paid trip orders, parent events | sale_management, portal, website |

> **Odoo Enterprise:** `school_management_admission` (and therefore
> `school_management_admission_ai`) depends on `sale_subscription`, which is an
> Enterprise module. Enterprise is licensed and is **not** in this repository.
> Without it, everything except those two modules still works.

---

## Repository layout

```
.
├── custom_addons/          # the 12 school modules (this is the Odoo addons path)
├── odoo_apps/              # optional third-party addons (empty for now)
├── docker/
│   ├── entrypoint.sh       # writes odoo.conf, installs on first start, test mode
│   └── no-enterprise/      # empty placeholder mounted when no Enterprise path is set
├── Dockerfile              # odoo:17.0 + tesseract + Python packages + the modules
├── docker-compose.yml      # db + odoo services, plus test-db + test (profile "test")
├── run-tests.sh            # runs the test suite in Docker
├── requirements.txt        # extra Python packages (pypdf, pytesseract)
├── .env.example            # settings template -> copy to .env
├── .dockerignore
└── .gitignore
```

---

## Run with Docker

Requirements: [Docker Desktop](https://www.docker.com/products/docker-desktop/)
(or Docker Engine with the compose plugin). Run every `docker compose`
command **from this folder** (where `docker-compose.yml` is).

### First start

```bash
cp .env.example .env          # then edit .env (passwords, demo data, Enterprise path)
docker compose up -d --build
docker compose logs -f odoo   # optional: watch the install (Ctrl+C to stop watching)
```

Open **http://localhost:8069** and log in with `admin` / `admin`. Change that
password right away (Settings → Users).

What happens on the first start:

1. PostgreSQL 15 starts; Odoo waits until it is ready.
2. `docker/entrypoint.sh` writes `odoo.conf` from your `.env` (no passwords are stored in git).
3. It creates the database `DB_NAME` and installs every module in `custom_addons`
   (or only the ones in `SCHOOL_MODULES`). Modules needing Enterprise are
   skipped with a message when `ENTERPRISE_ADDONS_PATH` is not set.
4. Odoo starts. Later starts skip the install and go straight to step 4.

The database and uploaded files are kept in Docker volumes (`db-data`,
`odoo-data`), so they survive `docker compose down` and rebuilds.

### Settings (`.env`)

| Setting | Default | What it does |
|---|---|---|
| `ODOO_PORT` | `8069` | Port on your computer |
| `DB_USER` / `DB_PASSWORD` | `odoo` / `odoo` | PostgreSQL credentials (container only) |
| `DB_NAME` | `school` | Database created and used by Odoo |
| `ADMIN_PASSWORD` | `admin` | Odoo master password (database manager / backups) |
| `LOAD_DEMO` | `false` | `true` = load demo students, classes, exams… (first install only) |
| `SCHOOL_MODULES` | `all` | `all`, or a comma list of modules to install |
| `UPDATE_ON_START` | `false` | `true` = update (`-u`) the modules on every start |
| `ENTERPRISE_ADDONS_PATH` | *(empty)* | Folder with Odoo 17 Enterprise addons (must contain `sale_subscription`) |
| `OLLAMA_URL` | `http://host.docker.internal:11434` | Ollama for Admission AI (runs on the host) |

`LOAD_DEMO` and `SCHOOL_MODULES` only matter for the **first** install. To
start over with different values, delete the data: `docker compose down -v`.

### Everyday commands

```bash
docker compose up -d                  # start (no rebuild)
docker compose down                   # stop; data is kept
docker compose logs -f odoo           # follow the Odoo log
docker compose ps                     # what is running
docker compose restart odoo           # restart Odoo only
docker compose exec odoo odoo shell -d school --no-http   # Odoo Python shell
docker compose down -v                # stop AND delete the database + files
```

### After changing module code

The image contains a copy of `custom_addons`, so pick one:

- **Rebuild and update** (what you would do on a server):
  ```bash
  docker compose up -d --build
  docker compose run --rm odoo odoo -u school_management --stop-after-init
  docker compose restart odoo
  ```
  Updating `school_management` also updates every module that depends on it.
  Or set `UPDATE_ON_START=true` in `.env` so every start runs the update.
- **Live code while developing:** uncomment the `./custom_addons` volume under
  the `odoo` service in `docker-compose.yml`, run `docker compose up -d`, then
  just `docker compose restart odoo` after Python changes (and run the `-u`
  command above after XML/data changes).

---

## Run the tests

```bash
./run-tests.sh                                          # all school modules
TEST_MODULES=school_management_library ./run-tests.sh   # one module
TEST_MODULES=school_management,school_management_academics ./run-tests.sh
```

How it works:

- A separate PostgreSQL (`test-db`) keeps its data **in memory**, so every run
  starts from an empty database and leaves nothing behind.
- The `test` container installs the modules **with demo data**, runs only the
  school modules' tests (`--test-tags /school_management,...`, not Odoo's own
  thousands of tests) and prints a summary such as
  `0 failed, 0 error(s) of 156 tests`.
- It tests the code **on disk** (`./custom_addons` is mounted), so no rebuild is
  needed after a code change.
- Exit code `0` = all tests passed, non-zero = failures, so the script works in CI.
- Your normal `db` / `odoo` containers and their data are not touched.

To find a failure in the output, search for `FAIL:` or `ERROR:`.
A full run takes about 2–3 minutes.

`./run-tests.sh` is the same as
`docker compose --profile test run --rm test` plus removing the test database
afterwards (`run --rm` alone leaves `test-db` running).

---

## Local development without Docker

The modules can also run on an Odoo 17 source checkout (e.g. from PyCharm).

1. Add both folders of this repo to `addons_path` in your Odoo config, next to
   Odoo's own addons (and Enterprise, if you have it):
   ```ini
   [options]
   addons_path = /path/to/enterprise,/path/to/odoo/addons,/path/to/this-repo/custom_addons,/path/to/this-repo/odoo_apps
   db_name = school_odoo_17
   http_port = 8017
   ```
   Keep this file **outside** the repo (or rely on `.gitignore`, which ignores
   `*.conf`): it holds the master password.
2. Install the extra Python packages into Odoo's environment:
   `pip install -r requirements.txt`
3. System tools: `wkhtmltopdf` 0.12.6 (with patched Qt) for PDF reports, and
   `tesseract` for Admission AI (`brew install tesseract`).
4. Install / update modules:
   ```bash
   ./odoo-bin -c your.conf -d school_odoo_17 -i school_management --stop-after-init   # install
   ./odoo-bin -c your.conf -d school_odoo_17 -u school_management --stop-after-init   # update
   ```
5. Run tests locally (uses that database, so prefer `./run-tests.sh`):
   ```bash
   ./odoo-bin -c your.conf -d school_odoo_17 -u school_management_library \
       --test-enable --test-tags /school_management_library --stop-after-init
   ```

---

## Admission AI (Ollama)

`school_management_admission_ai` reads uploaded documents (images, PDFs, text)
and fills the admission student lines. It talks to a **local**
[Ollama](https://ollama.com) server; nothing is sent to the internet.

Setup on macOS:

```bash
brew install ollama tesseract
brew services start ollama
ollama pull minicpm-v        # vision model, ~5 GB
```

Then choose the models in **School → Configuration → Settings → Admission AI**
(Ollama URL, text model, vision model).

Notes:

- **Speed:** vision models are slow on small machines. On an 8 GB Apple M1,
  `minicpm-v` needs about 3–6 minutes per image, which is longer than Odoo's
  request limit. The module stops cleanly (no server crash) shortly before
  `limit_time_real` and shows a message. Use a smaller vision model
  (e.g. `qwen2.5vl:3b`) or raise `limit_time_real` (Docker: 600 s by default).
- **PDF / text uploads** use the text model (`llama3.2` by default):
  `ollama pull llama3.2`.
- **Docker:** Ollama stays on the host; the container reaches it at
  `OLLAMA_URL` (`host.docker.internal:11434`). The module's install check for
  the `ollama` program is skipped in Docker (`SCHOOL_ADMISSION_AI_SKIP_PRECHECK=1`).
- **Without Docker,** installing the module checks that Ollama, a vision model,
  tesseract and the Python packages are present, and refuses to install
  otherwise. To skip that check (not recommended), start Odoo with
  `SCHOOL_ADMISSION_AI_SKIP_PRECHECK=1`.

---

## Git workflow

- Remote: `git@github.com:moustafakhairy4/school_management.git` (SSH).
- Typical flow:
  ```bash
  git checkout -b my-change
  ./run-tests.sh                 # make sure everything passes
  git add -A && git commit -m "Describe the change"
  git push -u origin my-change   # then open a pull request on GitHub
  ```
- `.gitignore` keeps out caches (`__pycache__`, `*.pyc`), virtualenvs,
  `.env`, Odoo config files (`*.conf`), database dumps, logs, editor folders
  and macOS `.DS_Store` files. It deliberately does **not** ignore `*.pot` /
  `*.po` (module translations) or `static/lib/` (bundled JS/CSS), which Odoo
  modules need.
- **SSH key for GitHub** (once per computer):
  ```bash
  ssh-keygen -t ed25519 -C "my-laptop" -f ~/.ssh/id_ed25519
  cat ~/.ssh/id_ed25519.pub      # paste into GitHub → Settings → SSH and GPG keys
  ssh-add --apple-use-keychain ~/.ssh/id_ed25519   # macOS: remember the passphrase
  ssh -T git@github.com          # should say "Hi <username>!"
  ```
  The key type on GitHub must be **Authentication Key**.

---

## Troubleshooting

| Problem | Fix |
|---|---|
| `no configuration file provided: not found` | Run `docker compose` from this folder, or pass `-f /path/to/docker-compose.yml` |
| `no such service: test` | Add the profile: `docker compose --profile test run --rm test` (or use `./run-tests.sh`) |
| Admission modules not installed in Docker | Set `ENTERPRISE_ADDONS_PATH` in `.env`, then `docker compose down -v && docker compose up -d` |
| `Unable to find Wkhtmltopdf` (local install) | Install wkhtmltopdf 0.12.6 with patched Qt. On Apple Silicon first run `softwareupdate --install-rosetta --agree-to-license`, then install the macOS `.pkg` from [wkhtmltopdf/packaging releases](https://github.com/wkhtmltopdf/packaging/releases/tag/0.12.6-2). The Docker image already includes it |
| Server restarts / connection lost during AI import | The AI call took longer than `limit_time_real`; see [Admission AI](#admission-ai-ollama) |
| Port 8069 already in use | Change `ODOO_PORT` in `.env` |
| Docker still runs old module code after `--build` (e.g. `Invalid field ...` after an update) | Recreate the container without old anonymous volumes: `docker compose up -d --force-recreate -V odoo`. (Setups built before the modules moved to `/opt/school` kept the first build's code in a volume.) |
| Report card shows no grades | Grades come from exams that are **Done/Sent** and linked to the card's **term**; then press **Compute** |
| `Permission denied (publickey)` on `git push` | The SSH key is not on your GitHub account yet; see [Git workflow](#git-workflow) |
