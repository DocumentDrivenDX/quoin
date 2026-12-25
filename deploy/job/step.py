"""One database step of the runbook, run as a one-time serverless job. Settings: see the runbook,
"Running a database step inside the workspace"."""
import base64, json, os, secrets, shutil, subprocess, sys, urllib.parse
from pathlib import Path
from databricks.sdk import WorkspaceClient

settings = json.loads(Path(sys.argv[1]).read_text())
volume = Path(settings["volume"])
work = Path("/tmp/w")
if work.exists():
    shutil.rmtree(work)
shutil.copytree(volume, work)
w = WorkspaceClient()
python = "/tmp/v/bin/python"
if not Path(python).exists():
    subprocess.run(["python", "-m", "venv", "--without-pip", "/tmp/v"], check=True)
    done = subprocess.run(
        ["python", "-m", "pip", "--python", python, "install", "--no-cache-dir", "-q",
         "--find-links", str(work / "runtime"), "-r", "operator-requirements.txt"],
        cwd=work, capture_output=True, text=True)
    print("pip", done.returncode, done.stdout[-1500:], done.stderr[-1500:], flush=True)
    if done.returncode:
        sys.exit(1)
cred = w.api_client.do("POST", "/api/2.0/postgres/credentials", body={"endpoint": settings["endpoint"]})
token = cred["token"]
me = w.current_user.me().user_name
dsn = "postgresql://%s:%s@%s:5432/databricks_postgres?sslmode=verify-full&sslrootcert=/etc/ssl/certs/ca-certificates.crt" % (
    urllib.parse.quote(me, safe=""), urllib.parse.quote(token, safe=""), settings["host"])
env = {"PATH": "/usr/bin:/bin", "HOME": "/tmp", "BATTEN_PROVISION_DATABASE_URL": dsn, **settings.get("env", {})}
secrets_seen = [token]
if settings.get("workspace_auth"):
    headers = w.config.authenticate()
    env["DATABRICKS_HOST"] = w.config.host
    env["DATABRICKS_TOKEN"] = headers["Authorization"].removeprefix("Bearer ")
    secrets_seen.append(env["DATABRICKS_TOKEN"])
if settings.get("ledger"):
    raw = w.secrets.get_secret(settings["scope"], "ledger-key").value
    env["BATTEN_LEDGER_KEY"] = base64.b64decode(raw).decode()
    secrets_seen.append(env["BATTEN_LEDGER_KEY"])
if settings.get("host_dsn"):
    env["HOST_DSN"] = base64.b64decode(w.secrets.get_secret(settings["scope"], "database-url").value).decode()
    secrets_seen.append(env["HOST_DSN"])
password = None
if settings.get("host_login"):
    password = secrets.token_urlsafe(32)
    env["NEW_PASSWORD"] = password
    secrets_seen.append(password)
    env["HOST_LOGIN"] = settings["host_login"]
command = [python, "-P", "-m", "batten.hosting.databricks", *settings["args"]] if "args" in settings else [python, "-P", str(work / settings["script"])]
done = subprocess.run(command, cwd=work, env=env, capture_output=True, text=True)
out = done.stdout + "\n" + done.stderr
for s in secrets_seen:
    out = out.replace(s, "<hidden>")
print(out[-6000:])
print("exit", done.returncode)
if done.returncode == 0 and password:
    conn = "host=%s port=5432 dbname=databricks_postgres user=%s password=%s sslmode=verify-full sslrootcert=/etc/ssl/certs/ca-certificates.crt" % (
        settings["host"], settings["host_login"], password)
    w.secrets.put_secret(settings["scope"], "database-url", string_value=conn)
    print("database-url written")
sys.exit(done.returncode)
