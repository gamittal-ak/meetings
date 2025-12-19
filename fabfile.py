from fabric import task


@task
def deploy(c):
    """
    Deploy/update the FastAPI app on a remote host (no Docker).
    Expects the repo to exist at repo_path and a .env file with HARPERDB_* vars.
    Usage: fab -H user@host deploy
    """
    repo_path = c.config.get("repo_path", "/opt/meetings_poc")
    venv = f"{repo_path}/.venv"

    c.run(f"test -d {repo_path} || (echo 'Repo not found at {repo_path}' && exit 1)")
    c.run(f"cd {repo_path} && git pull")
    c.run(f"python3 -m venv {venv}")
    c.run(f"{venv}/bin/pip install --upgrade pip")
    c.run(f"{venv}/bin/pip install -r {repo_path}/api/requirements.txt")

    # Restart uvicorn (simple pkill + nohup pattern; replace with systemd for prod)
    c.run("pkill -f 'uvicorn app.main:app' || true")
    c.run(
        f"cd {repo_path} && "
        f"set -a && [ -f .env ] && source .env || true && set +a && "
        f"cd api && nohup {venv}/bin/uvicorn app.main:app --host 0.0.0.0 --port 8000 "
        f"> {repo_path}/uvicorn.log 2>&1 &"
    )
