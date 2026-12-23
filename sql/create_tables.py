"""
Create the 8 DairyTrack business tables in the configured MySQL-compatible database.

Initialization Order (Required on a fresh database):
  1. Ensure the target database exists (`DB_NAME`, default `dairytrack_db`).
  2. Run Django framework migrations (`python manage.py migrate`) to create
     `auth_user`, `django_session`, and framework tables.
  3. Run this script (`python sql/create_tables.py`) to idempotently create
     the 8 business tables via `CREATE TABLE IF NOT EXISTS` without affecting
     existing data.

Run with: venv\\Scripts\\python.exe sql\\create_tables.py
"""
import os


def _load_env_file(env_path):
    """Load key=value pairs from .env without overriding already-set env vars."""
    if not os.path.isfile(env_path):
        return
    with open(env_path, encoding='utf-8') as f:
        for raw_line in f:
            line = raw_line.strip()
            if not line or line.startswith('#') or '=' not in line:
                continue
            if line.startswith('export '):
                line = line[len('export '):].strip()
            k, _, v = line.partition('=')
            k = k.strip()
            v = v.strip()
            if len(v) >= 2 and v[0] == v[-1] and v[0] in ('"', "'"):
                v = v[1:-1]
            if k:
                os.environ.setdefault(k, v)


_load_env_file(os.path.join(os.path.dirname(__file__), '..', '.env'))

import pymysql as MySQLdb

db_name = os.environ.get('DB_NAME') or os.environ.get('MYSQLDATABASE', 'dairytrack_db')
connect_kwargs = {
    'host': os.environ.get('DB_HOST') or os.environ.get('MYSQLHOST', '127.0.0.1'),
    'port': int(os.environ.get('DB_PORT') or os.environ.get('MYSQLPORT', '3306')),
    'user': os.environ.get('DB_USER') or os.environ.get('MYSQLUSER', 'root'),
    'passwd': os.environ.get('DB_PASSWORD') or os.environ.get('MYSQLPASSWORD', ''),
    'db': db_name,
    'charset': 'utf8mb4',
}

conn = MySQLdb.connect(**connect_kwargs)
cur = conn.cursor()

statements = [
    # 1. cooperatives
    """CREATE TABLE IF NOT EXISTS cooperatives (
        id             INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
        name           VARCHAR(255)  NOT NULL,
        contact_number VARCHAR(20)   NOT NULL,
        address        TEXT          NOT NULL,
        status         ENUM('active','inactive') NOT NULL DEFAULT 'active',
        created_at     DATETIME      NOT NULL DEFAULT CURRENT_TIMESTAMP,
        updated_at     DATETIME      NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci""",

    # 2. administrator_accounts
    """CREATE TABLE IF NOT EXISTS administrator_accounts (
        id             INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
        cooperative_id INT UNSIGNED  NOT NULL,
        auth_user_id   INT           NOT NULL,
        full_name      VARCHAR(255)  NOT NULL,
        is_active      TINYINT(1)    NOT NULL DEFAULT 1,
        active_coop_id INT UNSIGNED GENERATED ALWAYS AS (IF(is_active = 1, cooperative_id, NULL)) STORED,
        created_at     DATETIME      NOT NULL DEFAULT CURRENT_TIMESTAMP,
        updated_at     DATETIME      NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
        INDEX idx_admin_coop      (cooperative_id),
        UNIQUE KEY uq_active_coop (active_coop_id),
        UNIQUE KEY uq_auth_user   (auth_user_id),
        CONSTRAINT fk_admin_coop FOREIGN KEY (cooperative_id) REFERENCES cooperatives (id)
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci""",

    # 3. farmers
    """CREATE TABLE IF NOT EXISTS farmers (
        id             INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
        cooperative_id INT UNSIGNED  NOT NULL,
        farmer_code    VARCHAR(20)   NOT NULL,
        full_name      VARCHAR(255)  NOT NULL,
        phone          VARCHAR(20)   NOT NULL,
        address        TEXT          NOT NULL,
        created_by     INT UNSIGNED  NOT NULL,
        created_at     DATETIME      NOT NULL DEFAULT CURRENT_TIMESTAMP,
        updated_at     DATETIME      NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
        UNIQUE KEY uq_farmer_code (cooperative_id, farmer_code),
        CONSTRAINT fk_farmer_coop  FOREIGN KEY (cooperative_id) REFERENCES cooperatives (id),
        CONSTRAINT fk_farmer_admin FOREIGN KEY (created_by) REFERENCES administrator_accounts (id)
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci""",

    # 4. milk_rates
    """CREATE TABLE IF NOT EXISTS milk_rates (
        id             INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
        cooperative_id INT UNSIGNED  NOT NULL,
        fat_unit_rate  DECIMAL(10,2) NOT NULL,
        snf_unit_rate  DECIMAL(10,2) NOT NULL,
        effective_from DATE          NOT NULL,
        is_active      TINYINT(1)    NOT NULL DEFAULT 1,
        created_by     INT UNSIGNED  NOT NULL,
        created_at     DATETIME      NOT NULL DEFAULT CURRENT_TIMESTAMP,
        CONSTRAINT fk_rate_coop  FOREIGN KEY (cooperative_id) REFERENCES cooperatives (id),
        CONSTRAINT fk_rate_admin FOREIGN KEY (created_by) REFERENCES administrator_accounts (id)
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci""",

    # 5. milk_quality_tests
    """CREATE TABLE IF NOT EXISTS milk_quality_tests (
        id             INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
        cooperative_id INT UNSIGNED  NOT NULL,
        farmer_id      INT UNSIGNED  NOT NULL,
        tested_at      DATETIME      NOT NULL,
        entry_method   ENUM('DIRECT_SNF','LACTO_CALC') NOT NULL,
        fat            DECIMAL(5,2)  NOT NULL,
        snf            DECIMAL(5,2)  NOT NULL,
        clr            DECIMAL(5,2)  NULL,
        recorded_by    INT UNSIGNED  NOT NULL,
        created_at     DATETIME      NOT NULL DEFAULT CURRENT_TIMESTAMP,
        INDEX idx_test_farmer_date (cooperative_id, farmer_id, tested_at),
        CONSTRAINT fk_test_coop   FOREIGN KEY (cooperative_id) REFERENCES cooperatives (id),
        CONSTRAINT fk_test_farmer FOREIGN KEY (farmer_id)      REFERENCES farmers (id),
        CONSTRAINT fk_test_admin  FOREIGN KEY (recorded_by)    REFERENCES administrator_accounts (id)
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci""",

    # 6. milk_collections
    """CREATE TABLE IF NOT EXISTS milk_collections (
        id               INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
        cooperative_id   INT UNSIGNED  NOT NULL,
        collection_code  VARCHAR(20)   NOT NULL,
        farmer_id        INT UNSIGNED  NOT NULL,
        collection_date  DATE          NOT NULL,
        session          ENUM('Morning','Evening') NOT NULL,
        quantity         DECIMAL(10,2) NOT NULL,
        quality_test_id  INT UNSIGNED  NULL,
        entry_method     ENUM('DIRECT_SNF','LACTO_CALC','MANUAL') NOT NULL DEFAULT 'MANUAL',
        applied_fat      DECIMAL(5,2)  NULL,
        applied_snf      DECIMAL(5,2)  NULL,
        applied_clr      DECIMAL(5,2)  NULL,
        rate_id          INT UNSIGNED  NULL,
        fat_unit_rate    DECIMAL(10,2) NULL,
        snf_unit_rate    DECIMAL(10,2) NULL,
        rate_per_litre   DECIMAL(10,2) NULL,
        total_amount     DECIMAL(10,2) NULL,
        recorded_by      INT UNSIGNED  NOT NULL,
        created_at       DATETIME      NOT NULL DEFAULT CURRENT_TIMESTAMP,
        updated_at       DATETIME      NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
        UNIQUE KEY uq_collection_code (cooperative_id, collection_code),
        UNIQUE KEY uq_farmer_session  (cooperative_id, farmer_id, collection_date, session),
        CONSTRAINT fk_col_coop   FOREIGN KEY (cooperative_id)  REFERENCES cooperatives (id),
        CONSTRAINT fk_col_farmer FOREIGN KEY (farmer_id)       REFERENCES farmers (id),
        CONSTRAINT fk_col_test   FOREIGN KEY (quality_test_id) REFERENCES milk_quality_tests (id),
        CONSTRAINT fk_col_rate   FOREIGN KEY (rate_id)         REFERENCES milk_rates (id),
        CONSTRAINT fk_col_admin  FOREIGN KEY (recorded_by)     REFERENCES administrator_accounts (id)
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci""",

    # 7. farmer_payments
    """CREATE TABLE IF NOT EXISTS farmer_payments (
        id                  INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
        cooperative_id      INT UNSIGNED    NOT NULL,
        farmer_id           INT UNSIGNED    NOT NULL,
        payment_date        DATE            NOT NULL,
        period_start        DATE            NOT NULL,
        period_end          DATE            NOT NULL,
        total_amount        DECIMAL(10,2)   NOT NULL,
        payment_method      ENUM('Cash','Bank Transfer','Cheque','Mobile Payment') NOT NULL DEFAULT 'Cash',
        reference_number    VARCHAR(100)    NULL,
        notes               TEXT            NULL,
        recorded_by         INT UNSIGNED    NOT NULL,
        created_at          DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP,

        INDEX idx_pay_coop_farmer  (cooperative_id, farmer_id),
        INDEX idx_pay_coop_date    (cooperative_id, payment_date),
        INDEX idx_pay_period       (cooperative_id, period_start, period_end),

        CONSTRAINT fk_pay_coop   FOREIGN KEY (cooperative_id) REFERENCES cooperatives (id),
        CONSTRAINT fk_pay_farmer FOREIGN KEY (farmer_id)      REFERENCES farmers (id),
        CONSTRAINT fk_pay_admin  FOREIGN KEY (recorded_by)    REFERENCES administrator_accounts (id)
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci""",

    # 8. payment_allocations
    """CREATE TABLE IF NOT EXISTS payment_allocations (
        id                  INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
        payment_id          INT UNSIGNED    NOT NULL,
        milk_collection_id  INT UNSIGNED    NOT NULL,
        allocated_amount    DECIMAL(10,2)   NOT NULL,
        created_at          DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP,

        UNIQUE KEY uq_pay_collection (payment_id, milk_collection_id),

        CONSTRAINT fk_alloc_payment    FOREIGN KEY (payment_id)         REFERENCES farmer_payments (id),
        CONSTRAINT fk_alloc_collection FOREIGN KEY (milk_collection_id) REFERENCES milk_collections (id),

        CONSTRAINT chk_alloc_positive  CHECK (allocated_amount > 0)
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci""",

    # 9. password_reset_tokens
    """CREATE TABLE IF NOT EXISTS password_reset_tokens (
        id              INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
        auth_user_id    INT             NOT NULL,
        token_hash      CHAR(64)        NOT NULL,
        purpose         ENUM('password_reset','admin_transfer') NOT NULL DEFAULT 'password_reset',
        expires_at      DATETIME        NOT NULL,
        used_at         DATETIME        NULL,
        created_at      DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP,

        UNIQUE KEY uq_reset_token_hash (token_hash),
        INDEX idx_reset_user (auth_user_id),

        CONSTRAINT fk_reset_auth_user FOREIGN KEY (auth_user_id) REFERENCES auth_user (id) ON DELETE CASCADE
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci""",
]

for ddl in statements:
    tbl = ddl.split('EXISTS')[1].split('(')[0].strip()
    cur.execute(ddl)
    print(f'  OK  {tbl}')

# Idempotent schema upgrades for existing databases (admin handover support)
cur.execute(
    "SELECT COLUMN_NAME FROM INFORMATION_SCHEMA.COLUMNS "
    "WHERE TABLE_SCHEMA = %s AND TABLE_NAME = 'administrator_accounts'",
    [db_name],
)
admin_cols = {r[0] for r in cur.fetchall()}

cur.execute(
    "SELECT DISTINCT INDEX_NAME FROM INFORMATION_SCHEMA.STATISTICS "
    "WHERE TABLE_SCHEMA = %s AND TABLE_NAME = 'administrator_accounts'",
    [db_name],
)
admin_indexes = {r[0] for r in cur.fetchall()}

if 'idx_admin_coop' not in admin_indexes:
    cur.execute("ALTER TABLE administrator_accounts ADD INDEX idx_admin_coop (cooperative_id)")
    print('  UPG administrator_accounts.idx_admin_coop added')

if 'uq_coop' in admin_indexes:
    cur.execute("ALTER TABLE administrator_accounts DROP INDEX uq_coop")
    print('  UPG administrator_accounts.uq_coop dropped')

if 'active_coop_id' not in admin_cols:
    cur.execute(
        "ALTER TABLE administrator_accounts "
        "ADD COLUMN active_coop_id INT UNSIGNED "
        "GENERATED ALWAYS AS (IF(is_active = 1, cooperative_id, NULL)) STORED"
    )
    print('  UPG administrator_accounts.active_coop_id added')

if 'uq_active_coop' not in admin_indexes:
    cur.execute("ALTER TABLE administrator_accounts ADD UNIQUE KEY uq_active_coop (active_coop_id)")
    print('  UPG administrator_accounts.uq_active_coop added')

cur.execute(
    "SELECT COLUMN_NAME FROM INFORMATION_SCHEMA.COLUMNS "
    "WHERE TABLE_SCHEMA = %s AND TABLE_NAME = 'password_reset_tokens'",
    [db_name],
)
reset_cols = {r[0] for r in cur.fetchall()}

if 'purpose' not in reset_cols:
    cur.execute(
        "ALTER TABLE password_reset_tokens "
        "ADD COLUMN purpose ENUM('password_reset','admin_transfer') NOT NULL DEFAULT 'password_reset' "
        "AFTER token_hash"
    )
    print('  UPG password_reset_tokens.purpose added')

conn.commit()

cur.execute('SHOW TABLES')
all_tables = [r[0] for r in cur.fetchall()]
print(f'\nAll tables in {db_name}:')
for t in all_tables:
    print(f'  - {t}')

conn.close()
print('\nDone.')

