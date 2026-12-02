# Kisan Connect — SIH 26132 (Django + SQLite)

A full-stack **Farm-to-Buyer Agricultural Commerce & Analytics Platform** built with **Python**, **Django 6**, **SQLite**, and a responsive **Light/Dark Mode** UI.

## Roles & Features

1. **Farmer**
   - Register, sign in, manage profile, and reset forgotten passwords
   - Publish, edit, pause/remove produce listings with category, quality grade, harvest date, stock, and image upload
   - Process incoming orders step-by-step: **Pending → Accepted → Confirmed → Processing → Completed**
   - Reply to buyer inquiries & submit complaints to Admin

2. **Buyer**
   - Register, sign in, and browse the marketplace with search, category, grade, and price sorting
   - Place orders with live total calculation & atomic stock deduction
   - Track order progress in real time through the 4-stage visual stepper (**Pending → Accepted → Confirmed → Processing**)
   - Send pre-order inquiries to farmers & raise complaints to Admin

3. **Admin Command Center (`/admin-panel/`)**
   - Live sync analytics dashboard with Chart.js charts (Order Status Pipeline, Listings by Category, 7-Day Registrations & Orders) & auto-polling Activity Feed
   - **Users**: verify, suspend, or activate Farmers and Buyers
   - **Listings**: approve, flag, or delete produce listings
   - **Categories**: full CRUD + enable/disable toggle
   - **Inquiries**: monitor buyer-farmer inquiries & close/reopen
   - **Complaints**: update status (`Open` → `In Progress` → `Resolved` / `Dismissed`) and save resolution notes
   - Built-in Django DB Admin also available at `/django-admin/`

## Quick Start (After Cloning from GitHub)

```powershell
git clone <your-repo-url>
cd CA-3Danjgo
pip install -r requirements.txt
python manage.py migrate
python manage.py seed_kisan
python manage.py runserver
```

Open `http://127.0.0.1:8000/` in your browser.

## Demo Credentials (from `seed_kisan`)

| Role | Username | Password |
| :--- | :--- | :--- |
| **Admin** | `admin` | `admin123` |
| **Farmer** | `farmer_rajesh` | `kisan123` |
| **Farmer 2** | `farmer_anita` | `kisan123` |
| **Buyer** | `buyer_freshmart` | `buyer123` |
| **Buyer 2** | `buyer_arjun` | `buyer123` |

## Forgot Password (Local Demo Flow)
1. Click **Forgot password?** on `/accounts/login/`
2. Enter a registered email or username (e.g., `buyer_freshmart`)
3. Django generates a cryptographic password reset token (`default_token_generator`), logs the email to the server console, and displays a clickable **Local Demo Reset Link** on the confirmation screen so you can test password reset offline without SMTP.
