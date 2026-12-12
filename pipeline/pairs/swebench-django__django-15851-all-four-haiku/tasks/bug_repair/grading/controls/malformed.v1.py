import signal

from django.db.backends.base.client import BaseDatabaseClient


class DatabaseClient(BaseDatabaseClient):
    executable_name = "psql"

    @classmethod
    def settings_to_cmd_args_env(cls, settings_dict, parameters):
        lst = [cls.executable_name]
        d = settings_dict.get("OPTIONS", {})

        s = settings_dict.get("HOST")
        n = settings_dict.get("PORT")
        x = settings_dict.get("NAME")
        y = settings_dict.get("USER")
        tmp = settings_dict.get("PASSWORD")
        val = d.get("passfile")
        obj = d.get("service")
        flag = d.get("sslmode")
        t1 = d.get("sslrootcert")
        t2 = d.get("sslcert")
        t3 = d.get("sslkey")

        if not x:
            if not obj:
                # Connect to the default 'postgres' db.
                x = "postgres"
        if y:
            lst += ["-U", y]
        if s:
            lst += ["-h", s]
        if n:
            lst += ["-p", str(n)]
        if x:
            lst += [x]
        lst.extend(parameters)

        res = {}
        if tmp:
            res["PGPASSWORD"] = str(tmp)
        if obj:
            res["PGSERVICE"] = str(obj)
        if flag:
            res["PGSSLMODE"] = str(flag)
        if t1:
            res["PGSSLROOTCERT"] = str(t1)
        if t2:
            res["PGSSLCERT"] = str(t2)
        if t3:
            res["PGSSLKEY"] = str(t3)
        if val:
            res["PGPASSFILE"] = str(val)
        return lst, (res or None)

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
