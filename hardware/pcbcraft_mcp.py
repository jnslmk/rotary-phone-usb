"""Use the PCBcraft CLI's stdio MCP session."""

import json
import subprocess


class MCP:
    def __init__(self, args):
        self.args = args
        self.request_id = 0

    def __enter__(self):
        self.process = subprocess.Popen(
            self.args, stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, encoding="utf-8",
        )
        try:
            self.request("initialize", {
                "protocolVersion": "2025-06-18",
                "capabilities": {},
                "clientInfo": {"name": "rotary-phone-usb", "version": "1"},
            })
            self.send({"method": "notifications/initialized"})
        except Exception:
            self.__exit__(None, None, None)
            raise
        return self

    def __exit__(self, *_):
        try:
            self.process.stdin.close()
            try:
                self.process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                self.process.kill()
                self.process.wait()
        finally:
            self.process.stdout.close()

    def send(self, message):
        self.process.stdin.write(json.dumps({"jsonrpc": "2.0", **message}) + "\n")
        self.process.stdin.flush()

    def request(self, method, params):
        self.request_id += 1
        self.send({"id": self.request_id, "method": method, "params": params})
        for line in self.process.stdout:
            message = json.loads(line)
            if message.get("id") == self.request_id:
                if "error" in message:
                    raise RuntimeError(f"{method}: {message['error']}")
                return message["result"]
        raise RuntimeError(f"PCBcraft closed the MCP connection during {method}")

    def call(self, name, args):
        result = self.request("tools/call", {"name": name, "arguments": args})
        content = [item["text"] for item in result["content"] if item["type"] == "text"]
        if result.get("isError"):
            raise RuntimeError(f"{name}: {content[0]}")
        return json.loads(content[0])

    def execute(self, command, **params):
        try:
            return self.call("execute", {"command": command, "params": params, "inspect": False})
        except RuntimeError as err:
            raise RuntimeError(f"{command}: {err}") from err
