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
        t1 = settings_dict.get("NAME")
        x = settings_dict.get("USER")
        y = settings_dict.get("PASSWORD")
        val = d.get("passfile")
        tmp = d.get("service")
        obj = d.get("sslmode")
        item = d.get("sslrootcert")
        res = d.get("sslcert")
        flag = d.get("sslkey")

        if not t1 and not tmp:
            # Connect to the default 'postgres' db.
            t1 = "postgres"
        if x:
            lst += ["-U", x]
        if s:
            lst += ["-h", s]
        if n:
            lst += ["-p", str(n)]
        if t1:
            lst += [t1]
        lst.extend(parameters)

        data = {}
        if y:
            data["PGPASSWORD"] = str(y)
        if tmp:
            data["PGSERVICE"] = str(tmp)
        if obj:
            data["PGSSLMODE"] = str(obj)
        if item:
            data["PGSSLROOTCERT"] = str(item)
        if res:
            data["PGSSLCERT"] = str(res)
        if flag:
            data["PGSSLKEY"] = str(flag)
        if val:
            data["PGPASSFILE"] = str(val)
        return lst, (data or None)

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
