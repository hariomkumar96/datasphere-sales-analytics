# Datasphere Sales Analytics

Flask + MySQL + Pandas/Scikit-learn web app with login/registration, a sales dashboard
(KPIs, Chart.js charts, Seaborn/Matplotlib charts, filters) and a Random Forest prediction
module with single-order and CSV-upload prediction.

## Folder structure
```
datasphere/
├── app.py              # Flask routes, auth, APIs
├── database.py         # MySQL connection + schema loader
├── schema.sql          # users, sales, predictions tables
├── generate_data.py    # loads the 10k CSV into MySQL (or --synthetic)
├── ml_model.py         # Random Forest training, prediction, Seaborn charts
├── requirements.txt
├── .env.example        # copy to .env
├── data/India_Sales_Dataset_10000.csv
├── templates/          # login, register, dashboard, predict (+ base layouts)
├── static/css/style.css
└── static/js/          # main.js, dashboard.js, predict.js, chart.umd.min.js
```

## Run in VS Code (Windows, macOS or Linux)

### 1. Prerequisites
- Python 3.10+ (python.org) and VS Code with the **Python** extension
- MySQL 8 (or MariaDB) running locally, e.g. MySQL Installer on Windows or `brew install mysql` on macOS

### 2. Open the project
`File → Open Folder…` → select the `datasphere` folder.

### 3. Create a virtual environment
Terminal → New Terminal (Ctrl+` / Cmd+`):
```bash
python -m venv .venv
# Windows (PowerShell)
.venv\Scripts\Activate.ps1
# macOS / Linux
source .venv/bin/activate
```
Select the interpreter: `Ctrl+Shift+P` → **Python: Select Interpreter** → `.venv`.

### 4. Install packages
```bash
pip install -r requirements.txt
```

### 5. Configure the database
Copy `.env.example` to `.env` and set your MySQL password and secret key:
```
SECRET_KEY=any-long-random-string
DB_USER=root
DB_PASSWORD=your_mysql_password
```

### 6. Create the database and load the 10,000 sales rows
```bash
mysql -u root -p < schema.sql
python generate_data.py
```
`generate_data.py` loads `data/India_Sales_Dataset_10000.csv` into the `sales` table.
To generate a new synthetic dataset instead, run `python generate_data.py --synthetic`.

### 7. Start the website
Either press **F5** in VS Code (choose *Run Datasphere (Flask)*), or run:
```bash
python app.py
```
Open **http://127.0.0.1:5000** in your browser.

### 8. Use it
1. **Register** with name, email and a password of 8+ characters.
2. **Log in**. Protected pages redirect you to login until you do.
3. **Dashboard**: filter by city, category and date range; click *Generate charts* for Seaborn plots.
4. **Predictions**: enter one order, or upload a CSV with columns
   `City, Category, Product, Quantity_Sold, Unit_Price_INR, Discount_Percent`
   (add `Revenue_INR` and `Profit_INR` to see R² accuracy). Download a sample from the page.

The first prediction request trains the model (about 30 seconds on a small machine); later requests reuse it.

## Troubleshooting
- **Access denied for user**: check `DB_USER` / `DB_PASSWORD` in `.env`.
- **Unknown database**: the app creates it on first run; if not, run `schema.sql` again.
- **Module not found**: make sure VS Code uses the `.venv` interpreter.
