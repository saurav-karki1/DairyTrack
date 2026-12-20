"""DairyTrack project package.

Use PyMySQL as the MySQLdb driver so deployment hosts (Railway) do not need
native MySQL client libraries to build mysqlclient from source.
"""

import pymysql

# Django checks the mysqlclient version; PyMySQL is API-compatible here.
pymysql.version_info = (2, 2, 7, "final", 0)
pymysql.install_as_MySQLdb()
