import socket
from ipaddress import IPv4Address
from pathlib import Path

import psutil
from pydantic import Field
from pydantic_settings import BaseSettings


class Config(BaseSettings):
    """Параметры локального сервера."""

    port: int = Field(default=8000, ge=1, le=65535)
    lan_ip: IPv4Address | None = None
    db_path: Path = Path("data/play.sqlite")

    def address(self) -> str:
        """Находит адрес в локальной сети без обращения к интернету."""
        choices = [
            a.address
            for iface, items in psutil.net_if_addrs().items()
            if not iface.startswith(("utun", "bridge", "awdl", "llw", "docker", "veth", "tun"))
            for a in items
            if a.family == socket.AF_INET
            and IPv4Address(a.address).is_private
            and not IPv4Address(a.address).is_loopback
            and not IPv4Address(a.address).is_link_local
        ]
        if self.lan_ip:
            return str(self.lan_ip)
        if len(choices) > 1:
            raise RuntimeError("Укажите LAN_IP из списка " + ", ".join(choices))
        return choices[0] if choices else "127.0.0.1"
