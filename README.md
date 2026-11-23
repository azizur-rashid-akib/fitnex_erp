# Fitnex ERP 2.0

Fitnex ERP is an offline-first, object-oriented gym management desktop application for SQLite or XAMPP MySQL deployments.

## SQLite quick start

1. Create and activate the Windows virtual environment:
   ```powershell
   py -m venv .venv
   .\.venv\Scripts\Activate.ps1
   python -m pip install -r requirements.txt
   ```
2. Confirm `config/app_config.json` contains `"DB_MODE": "sqlite"`.
3. Seed demo data:
   ```powershell
   python -m database.seed_data
   ```
4. Launch the desktop app:
   ```powershell
   python main.py
   ```

## XAMPP MySQL mode

1. Start Apache and MySQL in XAMPP.
2. Set `DB_MODE` to `mysql` in `config/app_config.json`.
3. Configure `MYSQL_CONFIG` host, port, user, password, and database name.
4. Run:
   ```powershell
   python -m database.seed_data
   python main.py
   ```

Database tables and relationships can also be imported from `database/schema.sql` in phpMyAdmin.

## Demo credentials

- Owner: `owner` / `admin123`
- Manager: `manager` / `mgr123` — freeze PIN `4321`
- Trainer: `trainer` / `trn123`
- Member: code `FIT-1001` with member PIN `1234`

Additional seeded member PINs: `FIT-1002` `2345`, `FIT-1003` `3456`, `FIT-1004` `4567`, `FIT-1005` `5678`, `FIT-1006` `6789`.

## Local mobile portal

The desktop app starts FastAPI on port 8080 automatically. Open `http://<PC-LAN-IP>:8080` on a phone connected to the gym Wi-Fi, or use the **Gym Wi-Fi Portal QR** button in the Owner/Manager top bar.

## Build Windows executable

```powershell
python build_exe.py
```

The packaged app is created at:

```text
dist/FitnexERP/FitnexERP.exe
```

For an installer-style distribution, distribute the complete `dist/FitnexERP` folder. Runtime SQLite data and backups remain under the executable directory.

## Generate or activate a license

Show this PC's machine ID and activate it:

```powershell
python -m tools.generate_license --activate
```

Generate a key for a client Machine ID:

```powershell
python -m tools.generate_license "MACHINE:CLIENT-UUID" 
```

Copy the printed key into Fitnex's license activation screen or `config/license.key` on that client PC.
