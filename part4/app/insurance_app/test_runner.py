"""Test runner: builds the test database from the Part III DDL and seed (the tables Django does not manage),
then lets Django apply the Part IV migrations on top (keepdb) and loads the Part IV reference data."""
import shutil
import subprocess
import tempfile
from pathlib import Path
from django.conf import settings
from django.core.management import call_command
from django.test.runner import DiscoverRunner

P3 = Path(settings.BASE_DIR).parents[1] / "part3" / "schema"


class Part3SchemaRunner(DiscoverRunner):
    def setup_databases(self, **kwargs):
        db = settings.DATABASES["default"]
        name = db["TEST"]["NAME"]
        auth = ["-u", db["USER"], f"-p{db['PASSWORD']}", "-h", db["HOST"], "-P", str(db["PORT"])]
        subprocess.run(["mysql", *auth, "-e", f"DROP DATABASE IF EXISTS {name}; CREATE DATABASE {name} CHARACTER SET utf8mb4 COLLATE utf8mb4_general_ci"], check=True)
        for f in ("insurance_physical_mysql.sql", "seed_data_p3_mysql.sql"):
            with open(P3 / f) as fh:
                subprocess.run(["mysql", *auth, name], stdin=fh, check=True)
        tmp = Path(tempfile.mkdtemp(prefix="lake_test_")) / "lake"
        shutil.copytree(Path(settings.BASE_DIR).parents[1] / "part3" / "lake", tmp)
        settings.LAKE_ROOT = tmp          # tests land files and write models into a throw-away copy of the lake
        self.keepdb = True
        old = super().setup_databases(**kwargs)
        call_command("seed_part4", verbosity=0)
        return old

    def teardown_databases(self, old_config, **kwargs):
        pass   # keep the test database for inspection; it is rebuilt at the next run
