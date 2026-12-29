"""Comandi amministrativi consentiti per l'Agent."""

SERVICES = frozenset({
    "mmdvmhost",
    "dmrgateway",
    "ysfgateway",
    "dstargateway",
    "ircddbgateway",
    "aprsgateway",
    "p25gateway",
    "nxdngateway",
    "m17gateway",
})

SERVICE_ACTIONS = frozenset({
    "start",
    "stop",
    "restart",
    "status",
})

ALLOWED_COMMANDS = frozenset(
    f"service.{action} {service}"
    for action in SERVICE_ACTIONS
    for service in SERVICES
) | frozenset({
    "system.reboot",
})


def validate(command):
    if not isinstance(command, str):
        raise ValueError("Invalid system command")

    if command not in ALLOWED_COMMANDS:
        raise ValueError("System command not allowed")

    return command
