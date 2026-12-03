# Kisan Connect

A full-stack farm-to-buyer agricultural commerce and analytics platform built with Django and MongoDB.

## Features

- **Farmers:** manage profiles and produce listings, upload images, process orders, reply to inquiries, and submit complaints.
- **Buyers:** search and filter the marketplace, compare prices, place and track orders, contact farmers, and submit complaints.
- **Admins:** manage users, listings, categories, inquiries, complaints, and platform analytics.
- **Authentication:** custom Farmer, Buyer, and Admin roles, Django admin, and password reset.

The Django admin is available at `/django-admin/`.

## Requirements

- Python 3.12 or newer
- MongoDB 6.0 or newer, configured as a replica set, or MongoDB Atlas

Order placement and cancellation use multi-document transactions. A standalone MongoDB server is not sufficient; use Atlas or configure a local single-node replica set.

## Local setup (Windows PowerShell)

1. Install MongoDB Community Server and ensure its service is running.
2. Configure the local server as a single-node replica set. Add this to the existing `mongod.cfg` without replacing its other settings:

   ```yaml
   replication:
     replSetName: rs0
   ```

   Restart the MongoDB service, then initialize the replica set once:

   ```powershell
   mongosh "mongodb://127.0.0.1:27017" --eval "rs.initiate()"
   ```

   If the replica set is already initialized, check it with `mongosh "mongodb://127.0.0.1:27017" --eval "rs.status()"`.

3. Create and activate a virtual environment, then install the project dependencies:

   ```powershell
   py -m venv .venv
   .\.venv\Scripts\Activate.ps1
   python -m pip install -r requirements.txt
   ```

4. Create your local environment file and set a new Django secret:

   ```powershell
   Copy-Item .env.example .env
   ```

   Edit `.env` and set `DJANGO_SECRET_KEY` to a private random value. `.env` is ignored by Git.

5. Initialize MongoDB collections and Django system data:

   ```powershell
   python manage.py migrate
   ```

6. Start the development server:

   ```powershell
   python manage.py runserver
   ```

Open <http://127.0.0.1:8000/>.

## MongoDB Atlas

Create an Atlas cluster, create a database user, and add your client IP address to the project's IP access list. Copy the application connection string from Atlas and put it in `.env`:

```dotenv
MONGODB_URI=mongodb+srv://<database-user>:<password>@<cluster-host>/?retryWrites=true&w=majority
MONGODB_DATABASE=kisan_connect
```

Replace the placeholders locally and URL-encode special characters in the username or password. Never commit real connection strings or credentials. Atlas clusters support the transactions required by order workflows.

## Environment variables

| Variable | Purpose |
| --- | --- |
| `DJANGO_SECRET_KEY` | Django signing key; set a unique secret outside local development. |
| `MONGODB_URI` | MongoDB connection URI. Defaults to local MongoDB at `127.0.0.1:27017`. |
| `MONGODB_DATABASE` | Database name. Defaults to `kisan_connect`. |
| `DEBUG` | Enables Django debug mode locally; Render sets this to `False`. |
| `ALLOWED_HOSTS` | Optional comma-separated host allowlist; Render's assigned hostname is added automatically. |
| `CSRF_TRUSTED_ORIGINS` | Optional comma-separated HTTPS origins trusted for CSRF checks. |
| `CLOUDINARY_CLOUD_NAME` | Cloudinary cloud name; production requires the configured account credentials. |
| `CLOUDINARY_API_KEY` | Cloudinary API key, supplied through a private environment variable. |
| `CLOUDINARY_API_SECRET` | Cloudinary API secret, supplied through a private environment variable. |

The app uses PyMongo's default connection pooling; it does not impose unmeasured pool-size or timeout overrides. Monitor connection usage in MongoDB/Atlas and adjust only for observed workload needs.

Local development uses the local `media/` directory. When `DEBUG=False`, uploaded images use Cloudinary and static files use WhiteNoise's compressed manifest storage. Production startup refuses to use local media storage if Cloudinary credentials are missing.

## Moving existing SQLite records

The existing `db.sqlite3` is not deleted or modified by this migration. Back it up, and preserve the `media` directory because uploaded image files are stored on disk, not in MongoDB. Configure `.env` to point to a new, empty MongoDB database, then run:

```powershell
python manage.py migrate
python manage.py migrate_sqlite_data --source .\db.sqlite3 --dry-run
python manage.py migrate_sqlite_data --source .\db.sqlite3
```

The command reads SQLite without writing to it, creates new MongoDB ObjectId primary keys, remaps all project foreign keys, and retains password hashes, order numbers, timestamps, role data, and image paths. It refuses to run if target project collections already contain records or if it detects SQLite Django group memberships, user permission assignments, or admin log entries that it cannot safely translate. Django permission/content-type records are generated by MongoDB migrations. Existing browser sessions are not transferred; users will need to sign in again. Keep the SQLite backup until you have verified the migrated records and images.

The migration command checks the source for group memberships, user permission assignments, and admin log entries before making any writes.

Do not run the import against a production database until you have verified the Atlas URI and target database, made a separate backup, checked the target state, and reviewed the dry-run counts. The command is not run automatically during deployment.

### Moving existing local images to Cloudinary

The local `media/` directory is never deleted. After setting valid Atlas and Cloudinary credentials and `DEBUG=False`, preview local image uploads with:

```powershell
python manage.py migrate_local_media
```

The command skips assets already present in Cloudinary and reports missing local files. To perform the upload and update the database image paths, explicitly opt in:

```powershell
python manage.py migrate_local_media --execute
```

The command does not overwrite existing Cloudinary assets or remove local files. Keep a database backup and retain the local media directory until you verify the resulting image URLs.

## Checks and tests

Run Django checks and tests against a replica-set or Atlas MongoDB deployment:

```powershell
python manage.py check
python manage.py test
python manage.py migrate --plan
python manage.py collectstatic --noinput
```

The test runner uses its own test database. Do not configure production or important local data as the test database.

## Render deployment

Render is the primary host because this project is a Django-rendered application; a second Vercel deployment would duplicate the web app without a separate frontend requirement. The `render.yaml` Blueprint defines a single Python web service on `main`, runs deployment checks and static collection in `build.sh`, uses the `/health/` health check, and applies idempotent Django migrations before Gunicorn starts. It does not import SQLite records or seed categories automatically; category data is seeded separately as documented below.

Create or update the Render Blueprint from this repository and provide `MONGODB_URI`, `CLOUDINARY_API_KEY`, and `CLOUDINARY_API_SECRET` as private Render environment variables. `DJANGO_SECRET_KEY` is generated by Render and the Cloudinary cloud name is preconfigured. Confirm the Atlas user is restricted to the required database and that Atlas network access allows the Render service before deploying. Do not paste credentials into `render.yaml` or commit them.

The application uses local SQLite only as a preserved migration source. MongoDB Atlas is the production database. Do not point deployment migrations or tests at a database containing important data without a verified backup.

### Category data seed

The farmer listing form offers only these 10 parent categories: Vegetables, Fruits, Grains & Cereals, Dry Fruits & Nuts, Pulses & Legumes, Spices & Herbs, Oilseeds, Dairy Products, Flowers, and Other Agricultural Produce. The `seed_produce_categories` command creates only missing parent categories. It never creates or modifies users or listings. Without flags it is a read-only preview. After deployment, first verify in the Render service settings that `DEBUG` is false and `MONGODB_URI` points to the intended Atlas database. In the Render Shell, preview and then explicitly apply:

```shell
python manage.py seed_produce_categories
python manage.py seed_produce_categories --apply
```

The apply run is idempotent and creates the requested categories in the configured MongoDB database. It creates category records only; it does not create users, listings, orders, or images. Previously seeded individual categories are retained; existing listings continue to reference their current categories. No automatic category mapping or deletion is performed. When a farmer edits a listing that still uses a legacy category, the form requires selecting a parent category, and the listing changes only when that farmer saves it. Do not run the seed command if the service's database target is uncertain; public page labels are not a substitute for checking Render's private environment configuration.
