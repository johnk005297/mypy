import typer

import sys
import platform
import logging

from . import __version__
from . import __supported_OS__
from bimutils.git_tools import git_app
from bimutils.postgre_tools.cli import sql_app
from bimutils.bimeister.feature_toggles import ft_app
from bimutils.docker_tools import docker_app
from bimutils.bimeister.cli import lic_app
from bimutils.vsphere_tools.cli import vsphere_app
from bimutils.bimeister.cli import auth_app
from bimutils.test_tools.cli import tests_app
from bimutils.tui.app import BimutilsTUI
from bimutils.bimeister.bimeister_tools import print_bim_version
from bimutils.bimeister.interactive.dispatcher import launch_menu
from bimutils.common.mlogger import file_logger, Logs
from bimutils.common.startup import initialize
initialize() # load credentials from .env file


app = typer.Typer(
    add_completion=False,
    pretty_exceptions_enable=False,
    context_settings={"help_option_names": ["-h", "--help"]}
    )

def version_callback(value: bool):
    if value:
        print(f"version: {__version__}")
        print(f"os: {__supported_OS__}")
        raise typer.Exit()

@app.callback(invoke_without_command=True)
def main(
    version: bool = typer.Option(None, "-V", "--version",
                                 callback=version_callback,
                                 help="Show bimutils version."),
    url: str = typer.Option(None, "--url", help="Check bimeister version.")
        ):
        if url:
            print_bim_version(url)
            raise typer.Exit()

app.add_typer(git_app, name="git")
app.add_typer(sql_app, name="sql")
app.add_typer(ft_app, name="ft")
app.add_typer(docker_app, name="image")
app.add_typer(lic_app, name="license")
app.add_typer(vsphere_app, name="vsphere")
app.add_typer(auth_app)
app.add_typer(tests_app, name="test")

@app.command()
def ui():
    """ Launch Textual UI. Status: not ready"""
    BimutilsTUI().run()

def run():
    if platform.system() == 'Linux':
        import readline # support command history(pressing the UP arrow) 

    logs = Logs()
    logs.set_full_access_to_log_file(logs.filepath, 0o666)
    file_logger(logs.filepath, logLevel=logging.INFO)

    if len(sys.argv) > 1:
        try:
            app()
        except typer.Abort:
            sys.exit(1)
    else:
        try:
            launch_menu()
        except KeyboardInterrupt:
            print('\nKeyboardInterrupt')

if __name__ == "__main__":
    run()