"""Esecutore dei comandi amministrativi dell'Agent."""

import subprocess
from system_commands import validate


class SystemExecutor:
    def __init__(self, reboot_enabled=False):
        self.reboot_enabled = reboot_enabled

    def execute(self, command):
        command = validate(command)


        if command == "system.reboot":
            if not self.reboot_enabled:
                return {
                    "success": False,
                    "message": "Remote reboot disabled",
                }

            return {
                "success": True,
                "message": "Reboot accepted",
                "reboot_pending": True,
            }

        action, service = command.split()
        action = action.split(".", 1)[1]
        unit = service + ".service"

        if action == "status":
            args = [
                "/usr/bin/systemctl", "show", unit,
                "--property=LoadState",
                "--property=ActiveState",
                "--property=SubState",
                "--property=UnitFileState",
            ]
        else:
            args = ["/usr/bin/systemctl", action, unit]

        try:
            result = subprocess.run(
                args,
                capture_output=True,
                text=True,
                timeout=60,
            )

            return {
                "success": result.returncode == 0,
                "message": (
                    result.stdout.strip()
                    or result.stderr.strip()
                    or f"{action} {unit}: OK"
                )[:256],
            }

        except (OSError, subprocess.TimeoutExpired) as exc:
            return {
                "success": False,
                "message": str(exc)[:256],
            }
