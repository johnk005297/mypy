import typer

from .service import check_login

# tests_app CLI
tests_app = typer.Typer(help="Perform tests within Bimeister UI. Status: not ready")

@tests_app.command("login", help="Check login procedure under certain user")
def test_login(
    url: str = typer.Option(..., "--url", help="Bimeister URL."),
    user: str = typer.Option("admin", "-u", "--user", help="Username"),
    password: str = typer.Option("Qwerty12345!", "-p", "--password", help="User's password"),
    provider: str = typer.Option(r"Local|Локальный", "-pr", "--provider", help="Authentication provider"),
    interactive: bool = typer.Option("False", "-i", "--interactive", help="Show steps in interactive mode")
):
    check_login(url, user, password, interactive, provider)