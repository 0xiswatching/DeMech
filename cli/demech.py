
import json
import os

import requests
import typer

app = typer.Typer(add_completion=False)

COORD = os.getenv("COORD_URL", "http://localhost:7000")


@app.command()
def task(
    action: str,
    reward: float = 1.0,
    deadline: int = 600,
    spec: str = "specs/demo.json",
    task: str = "",
    index: int = 0,
) -> None:
    """
    Small helper for talking to the coordinator API from the shell.

    Examples:

        demech.py task create
        demech.py task list
        demech.py task proof --task <id> --index 0
    """
    if action == "create":
        with open(spec, "r", encoding="utf-8") as f:
            d = json.load(f)
        resp = requests.post(
            COORD + "/api/tasks/create",
            json={"payload": d, "reward": reward, "deadline_s": deadline},
            timeout=10,
        ).json()
        typer.echo(json.dumps(resp, indent=2))
    elif action == "list":
        r = requests.get(COORD + "/api/tasks/all", timeout=10).json()
        typer.echo(json.dumps(r, indent=2))
    elif action == "proof":
        r = requests.get(
            COORD + "/api/tasks/proof",
            params={"task": task, "index": index},
            timeout=10,
        ).json()
        typer.echo(json.dumps(r, indent=2))
    elif action == "complete":
        r = requests.post(
            COORD + "/api/tasks/complete",
            json={"task": task},
            timeout=10,
        ).json()
        typer.echo(json.dumps(r, indent=2))
    else:
        typer.echo("Unknown task action")


if __name__ == "__main__":
    app()
