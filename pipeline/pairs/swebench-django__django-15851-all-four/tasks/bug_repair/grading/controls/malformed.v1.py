import signal

from django.db.backends.base.client import BaseDatabaseClient


class DatabaseClient(BaseDatabaseClient):
    executable_name = "psql"

    @classmethod
    def settings_to_cmd_args_env(cls, settings_dict, parameters):
        v1 = [cls.executable_name]
        v2 = settings_dict.get("OPTIONS", {})

        v3 = settings_dict.get("HOST")
        v4 = settings_dict.get("PORT")
        v5 = settings_dict.get("NAME")
        v6 = settings_dict.get("USER")
        v7 = settings_dict.get("PASSWORD")
        v8 = v2.get("passfile")
        v9 = v2.get("service")
        v10 = v2.get("sslmode")
        v11 = v2.get("sslrootcert")
        v12 = v2.get("sslcert")
        v13 = v2.get("sslkey")

        if not v5:
            if not v9:
                # Connect to the default 'postgres' db.
                v5 = "postgres"
        if v6:
            v1 += ["-U", v6]
        if v3:
            v1 += ["-h", v3]
        if v4:
            v1 += ["-p", str(v4)]
        if v5:
            v1 += [v5]
        v1.extend(parameters)

        v14 = {}
        if v7:
            v14["PGPASSWORD"] = str(v7)
        if v9:
            v14["PGSERVICE"] = str(v9)
        if v10:
            v14["PGSSLMODE"] = str(v10)
        if v11:
            v14["PGSSLROOTCERT"] = str(v11)
        if v12:
            v14["PGSSLCERT"] = str(v12)
        if v13:
            v14["PGSSLKEY"] = str(v13)
        if v8:
            v14["PGPASSFILE"] = str(v8)
        return v1, (v14 or None)

    def runshell(self, parameters):
        sigint_handler = signal.getsignal(signal.SIGINT)
        try:
            # Allow SIGINT to pass to psql to abort queries.
            signal.signal(signal.SIGINT, signal.SIG_IGN)
            super().runshell(parameters)
        finally:
            # Restore the original SIGINT handler.
            signal.signal(signal.SIGINT, sigint_handler)

)
