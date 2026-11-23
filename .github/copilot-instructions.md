# Fitnex ERP Engineering Instructions

## Architecture requirements

- Implement all production behavior with strict object-oriented Python.
- Use inheritance for shared role and exporter contracts.
- Encapsulate mutable state; expose validated mutations through properties and methods.
- Use polymorphism for interchangeable implementations such as PDF exporters and database adapters.
- Use the repository/adapter pattern. Business logic must depend on `DatabaseManager` from `database/db_manager.py`, never on a database engine or vendor-specific session implementation directly.
- Add type hints to public and core private methods and meaningful docstrings to core classes and methods.
- Preserve named module and class contracts from the Fitnex ERP academic and commercial specifications.

## Database rules

- SQLAlchemy ORM is the only application database layer.
- Never write raw SQL strings, execute raw SQL, or use vendor-specific query APIs in application code.
- Obtain database access and sessions only through `DatabaseManager` and SQLAlchemy ORM sessions.
- Keep SQLite and XAMPP MySQL switching behind `Settings.DB_MODE`; do not scatter database configuration through the UI or services.
- Do not implement `DELETE` or `UPDATE` operations for `audit_logs` or `transactions`. These ledgers are immutable and append-only.
- Never add a general delete/update repository method that can be used on immutable ledger models.

## GUI and user experience

- Build Flet desktop interfaces using the approved Material 3 dark theme.
- Use one class per view or modal, with a small, testable model/service dependency boundary.
- Keep views modular and permission-driven. Users may access only features allowed by `get_dashboard_permissions()`.
- Follow the Fitnex dark palette and the 1360 x 820 desktop window target.
- Do not perform direct database mutations inside Flet event markup; delegate mutations to services/repositories.

## Files, security, and packaging

- Use `pathlib.Path` for every Windows file-system path. Do not use ad hoc string path joins.
- Resolve PyInstaller runtime-writable files relative to `sys.executable` or a documented writable application directory when bundled.
- Keep source templates, static assets, and branding data separate from mutable runtime data.
- Use bcrypt for passwords and PINs and HMAC-SHA256 for hardware license validation.
- Encode only the static member QR token; every scan must verify the live member record.
- Preserve academic-friendly separation of concerns and record clear viva-oriented class responsibilities.

## Quality gates

- Keep new modules importable and free from circular dependencies.
- Add focused pytest coverage for OOP contracts, freeze rules, permissions, ledgers, PDFs, and POS behavior.
- Do not bypass an error, warning, or failed test by weakening the specification.
- Never implement a feature that compromises the immutable ledgers or role restrictions.
