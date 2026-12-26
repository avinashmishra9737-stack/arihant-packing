# Arihant Packaging – Box Production & Tracking Management System

A beginner-friendly Flask + PostgreSQL production tracking application for **ARIHANT PACKAGING**.

## 1. What this project does

Main flow:

**Admin Login → Dashboard → Auto Plant → Printing → Gluing → Available Balance → Cumulative Dispatch → Reports**

Only Auto Plant, Printing and Gluing use Waste/Missing. Dispatch does not.

The project follows the supplied requirements: production entry, cumulative box-type balance, dispatch history, dashboard, reports, PDF/Excel export, authentication, validation and responsive design.

## 2. Requirements

Install:

- Python 3.11+ recommended
- PostgreSQL
- pgAdmin 4
- VS Code

Internet is not required for Flask itself. Bootstrap, Font Awesome and Chart.js are loaded from CDNs by the templates, so an internet connection helps the UI libraries load.

## 3. Project structure

```text
arihant_packaging/
├── app.py
├── config.py
├── database.py
├── requirements.txt
├── README.md
├── schema.sql
├── templates/
│   ├── base.html
│   ├── login.html
│   ├── create_admin.html
│   ├── dashboard.html
│   ├── production.html
│   ├── production_history.html
│   ├── dispatch.html
│   ├── dispatch_history.html
│   ├── reports.html
│   ├── waste_report.html
│   ├── missing_report.html
│   ├── box_types.html
│   └── error.html
├── static/
│   ├── css/style.css
│   ├── js/script.js
│   └── images/
└── exports/
```

## 4. Create the PostgreSQL database

Open pgAdmin 4.

Create a database named:

```text
arihant_packaging_db
```

You can also use SQL:

```sql
CREATE DATABASE arihant_packaging_db;
```

Open the Query Tool for `arihant_packaging_db`.

Run the complete contents of `schema.sql`.

The schema creates:

- users
- box_types
- production
- dispatch

It also adds useful indexes and four starter box types.

## 5. Database credentials

Open `config.py`.

Set your PostgreSQL details:

```python
DB_HOST = "localhost"
DB_PORT = "5432"
DB_NAME = "arihant_packaging_db"
DB_USER = "postgres"
DB_PASSWORD = "YOUR_POSTGRES_PASSWORD"
```

For better security on a real deployment, use environment variables instead of putting the password in source code.

You can set:

```text
DB_HOST
DB_PORT
DB_NAME
DB_USER
DB_PASSWORD
SECRET_KEY
```

The application reads those environment variables automatically.

## 6. Create a virtual environment

In VS Code terminal:

```powershell
python -m venv venv
```

Activate it:

```powershell
venv\Scripts\activate
```

If PowerShell blocks activation, use Command Prompt:

```cmd
venv\Scripts\activate.bat
```

## 7. Install packages

```powershell
pip install -r requirements.txt
```

## 8. Create the first Admin account

The application does not expose a public default password.

For first-time local setup, temporarily enable the setup route.

In PowerShell:

```powershell
$env:ALLOW_ADMIN_SETUP="1"
python app.py
```

Open:

```text
http://127.0.0.1:5000/create-admin
```

Create your Admin username and password.

Then stop Flask with Ctrl+C.

Disable the setup variable:

```powershell
Remove-Item Env:ALLOW_ADMIN_SETUP
```

Start Flask again:

```powershell
python app.py
```

Now use:

```text
http://127.0.0.1:5000/login
```

Do not leave `ALLOW_ADMIN_SETUP=1` enabled in a real deployment.

## 9. Login

Enter the Admin username and password you created.

After successful login, the application opens the Dashboard.

## 10. Add or manage Box Types

Open:

**Box Types**

Examples:

- Carton A
- Carton B
- Shipping Box
- Custom Box

A box type cannot be deleted after it has been used in production or dispatch history.

## 11. Enter Production

Open:

**Production → New Production**

Enter:

### Auto Plant

```text
Auto Planted
Waste
Missing
```

Available for Printing is:

```text
Auto Planted - Waste - Missing
```

### Printing

```text
Printed
Printing Waste
Printing Missing
```

The application prevents:

```text
Printed + Waste + Missing
```

from exceeding Auto Plant available quantity.

### Gluing

```text
Glued
Gluing Waste
Gluing Missing
```

The application prevents:

```text
Glued + Waste + Missing
```

from exceeding Printed quantity.

## 12. Cumulative Dispatch logic

Dispatch is intentionally different from production.

It does not ask for Waste or Missing.

For each box type:

```text
Opening Balance
+ New Production
= Available
```

Then:

```text
Available
- Dispatch
= Closing Balance
```

Different box types are kept separate.

Example:

```text
Carton A opening balance = 2,000
New production           = 4,000
Available                = 6,000
Dispatch                 = 3,000
Closing balance          = 3,000
```

A later production amount for Carton A increases the Carton A balance. Carton B is not mixed into it.

## 13. Production History

Open:

**Production History**

Available filters:

- Box type
- From date
- To date
- Search

Admins can edit and delete production records.

## 14. Dispatch History

Open:

**Dispatch History**

It shows:

- Date
- Box
- Previous balance
- New production
- Available
- Dispatched
- Remaining

Admins can delete dispatch records.

## 15. Dashboard

The Dashboard shows:

- Total Auto Planted
- Total Printed
- Total Glued
- Total Dispatched
- Total Waste
- Total Missing
- Current available balance by box type
- Production chart
- Production efficiency
- Production flow
- Recent production entries

The displayed efficiency is:

```text
Total Dispatched / Total Auto Planted × 100
```

For period-specific business analysis, use Reports because cumulative dispatch can include older production.

## 16. Reports

Open:

**Reports**

Select:

- From Date
- To Date
- Box Type

The report shows:

### Production Summary

- Auto Plant
- Printing
- Gluing
- Waste
- Missing

### Dispatch Summary

- Opening
- New Production
- Available
- Dispatched
- Closing

### Current Box Availability

Current cumulative available quantity for every box type.

## 17. Waste Report

Open:

**Reports → Waste Report**

It includes:

- Auto Plant Waste
- Printing Waste
- Gluing Waste
- Total Waste

Dispatch is excluded.

## 18. Missing Report

Open:

**Reports → Missing Report**

It includes:

- Auto Plant Missing
- Printing Missing
- Gluing Missing
- Total Missing

Dispatch is excluded.

## 19. PDF Export

From Reports, click **PDF**.

The generated report includes:

- Arihant Packaging title
- Report period
- Production summary
- Waste
- Missing
- Dispatch
- Current box availability
- Dispatch balance summary

## 20. Excel Export

From Reports, click **Excel**.

The workbook contains:

- Production sheet
- Dispatch sheet

## 21. Security

The project includes:

- Password hashing with Werkzeug
- Session-based login
- Admin route protection
- Viewer-safe read routes
- Server-side authorization checks
- Parameterized PostgreSQL queries
- Non-negative validation
- Secret/config separation
- No default public production password

## 22. Run the website

From the project folder:

```powershell
venv\Scripts\activate
python app.py
```

Open:

```text
http://127.0.0.1:5000
```

## 23. Common errors

### `ModuleNotFoundError`

Run:

```powershell
pip install -r requirements.txt
```

Make sure the virtual environment is active.

### Database connection failed

Check:

- PostgreSQL service is running
- Database name
- PostgreSQL username
- PostgreSQL password
- Port, normally 5432

### Relation does not exist

Run `schema.sql` inside the correct `arihant_packaging_db` database.

### Login says invalid username/password

Make sure the Admin was created through `/create-admin` while setup was enabled.

### PDF export error

Run:

```powershell
pip install reportlab
```

### Excel export error

Run:

```powershell
pip install openpyxl
```

### Bootstrap/icons/chart not loading

Check your internet connection because those frontend libraries are loaded from CDNs.

## 24. Important business validation

The application prevents:

- Negative quantities
- Empty required fields
- Invalid dates
- Printing usage above Auto Plant available quantity
- Gluing usage above Printed quantity
- Dispatch above cumulative available quantity

Dispatch never creates Waste or Missing.

## 25. Beginner workflow

```text
1. Create PostgreSQL database
2. Run schema.sql
3. Set DB credentials
4. Create virtual environment
5. Install requirements
6. Create Admin account
7. Start Flask
8. Login
9. Add/confirm Box Types
10. Enter Production
11. Check Production History
12. Dispatch available boxes
13. Check Dispatch History
14. Open Reports
15. Export PDF/Excel
```

## 26. Production example

For:

```text
Auto Planted = 10,000
Auto Waste   = 100
Auto Missing = 50
```

Auto Plant available:

```text
9,850
```

If:

```text
Printed       = 9,700
Print Waste   = 100
Print Missing = 50
```

nothing remains after Printing.

For another valid record, Gluing must not consume more than the Printed quantity.

## 27. Note about dispatch transaction display

The current application treats the balance before a dispatch as the transaction's opening balance. The dispatch entry itself does not invent a new production amount; production enters the cumulative balance through completed Gluing records. This prevents duplicate counting of production.

## 28. Final check

The intended workflow is:

```text
Admin Login
    ↓
Dashboard
    ↓
Production Entry
    ↓
Auto Plant
    ↓
Printing
    ↓
Gluing
    ↓
Cumulative Box Balance
    ↓
Dispatch
    ↓
Reports
    ↓
PDF / Excel
```
