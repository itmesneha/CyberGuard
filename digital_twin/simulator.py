from typing import Dict

class DigitalTwin:
    def __init__(self, topology: dict):
        # Initialize all hosts as healthy
        self.host_state: Dict[str, str] = {
            name: "healthy" for name in topology["assets"].keys()
        }

    def is_allowed(self, dst_asset: str) -> bool:
        """Return False if the host is quarantined or isolated."""
        return self.host_state.get(dst_asset) == "healthy"

    def apply_action(self, action: dict):
        """
        action example:
        {
          "type": "quarantine_host",
          "target": "WebServer_1"
        }
        """
        if action["type"] == "quarantine_host":
            self.host_state[action["target"]] = "quarantined"

        if action["type"] == "isolate_host":
            self.host_state[action["target"]] = "isolated"
