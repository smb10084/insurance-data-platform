"""Django settings for the Part IV workflow application (NYU CSCI-GA.2433, Fall 2026).

Configuration comes from environment variables so the same code runs on the local MariaDB/MySQL test
server and on Azure Database for MySQL (Flexible Server) + Azure App Service. No secret is stored in code:
on Azure the password is read from Key Vault into the App Service setting DB_PASSWORD.
"""
import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent          # part4/app
PART4_DIR = BASE_DIR.parent                                # part4
LAKE_ROOT = Path(os.environ.get("LAKE_ROOT", PART4_DIR / "lake"))   # data lake (bronze / silver / gold)

SECRET_KEY = os.environ.get("DJANGO_SECRET_KEY", "dev-only-key-not-for-production-7f3c2a")
DEBUG = os.environ.get("DJANGO_DEBUG", "1") == "1"
PIPELINE_TOKEN = os.environ.get("PIPELINE_TOKEN", "")      # shared secret of the nightly scheduler (Key Vault on Azure); empty = endpoint off
ALLOWED_HOSTS = os.environ.get("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1,.azurewebsites.net").split(",")
CSRF_TRUSTED_ORIGINS = [o for o in os.environ.get("DJANGO_CSRF_ORIGINS", "https://*.azurewebsites.net").split(",") if o]

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "django.contrib.humanize",
    "core",          # ORM mapping of the Part III physical schema (managed = False: the DDL stays the source of truth)
    "workflow",      # new Part IV workflow tables (managed by Django migrations) + web UI
    "riskengine",    # data-driven module: pipeline, data quality, drift, re-training, NLP, explanations
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "workflow.middleware.QueryCountMiddleware",
]

ROOT_URLCONF = "insurance_app.urls"
TEMPLATES = [{
    "BACKEND": "django.template.backends.django.DjangoTemplates",
    "DIRS": [BASE_DIR / "templates"],
    "APP_DIRS": True,
    "OPTIONS": {"context_processors": [
        "django.template.context_processors.request",
        "django.contrib.auth.context_processors.auth",
        "django.contrib.messages.context_processors.messages",
        "workflow.context.roles",
    ]},
}]
WSGI_APPLICATION = "insurance_app.wsgi.application"

# ---------------------------------------------------------------- database (MySQL 8.0 / MariaDB 10.11 through PyMySQL)
import pymysql
pymysql.install_as_MySQLdb()
pymysql.version_info = (2, 2, 1, "final", 0)    # Django checks the mysqlclient version; PyMySQL is API compatible
_ssl = os.environ.get("DB_SSL", "0") == "1"
DATABASES = {"default": {
    "ENGINE": "django.db.backends.mysql",
    "NAME": os.environ.get("DB_NAME", "insurance_p3"),
    "USER": os.environ.get("DB_USER", "app"),
    "PASSWORD": os.environ.get("DB_PASSWORD", "apppw"),
    "HOST": os.environ.get("DB_HOST", "127.0.0.1"),
    "PORT": os.environ.get("DB_PORT", "3306"),
    "CONN_MAX_AGE": int(os.environ.get("DB_CONN_MAX_AGE", "60")),     # persistent connections (ORM optimization)
    "OPTIONS": {"charset": "utf8mb4", "init_command": "SET sql_mode='STRICT_TRANS_TABLES'",
                **({"ssl": {"ca": os.environ.get("DB_SSL_CA", "/etc/ssl/certs/ca-certificates.crt")}} if _ssl else {})},
    "TEST": {"NAME": "test_insurance_p4"},
}}

AUTH_PASSWORD_VALIDATORS = [{"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"}]
LANGUAGE_CODE = "en-us"
TIME_ZONE = "America/New_York"
USE_I18N = True
USE_TZ = False                      # the Part III schema stores local TIMESTAMP values
STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
STATICFILES_DIRS = [BASE_DIR / "static"]
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
LOGIN_URL = "login"
LOGIN_REDIRECT_URL = "home"
LOGOUT_REDIRECT_URL = "login"
MEDIA_ROOT = LAKE_ROOT              # uploaded evidence lands in the bronze zone of the lake
DATA_UPLOAD_MAX_MEMORY_SIZE = 5 * 1024 * 1024
LOGGING = {"version": 1, "disable_existing_loggers": False,
           "handlers": {"console": {"class": "logging.StreamHandler"}},
           "loggers": {"riskengine": {"handlers": ["console"], "level": "INFO"},
                       "workflow": {"handlers": ["console"], "level": "INFO"}}}
TEST_RUNNER = "insurance_app.test_runner.Part3SchemaRunner"
