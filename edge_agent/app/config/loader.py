
from __future__ import annotations

from dataclasses import dataclass
import os
import tomllib


@dataclass
class KeysCfg:
    key_file: str


@dataclass
class UplinkCfg:
    url: str


@dataclass
class Ros2Cfg:
    enable: bool = False
    frame_id: str = "odom"
    base_link: str = "base_link"
    max_linear: float = 1.0
    max_angular: float = 1.0


@dataclass
class TelemetryCfg:
    log_dir: str = "telemetry_logs"
    batch_size: int = 16


@dataclass
class SafetyCfg:
    stop_on_uplink_loss: bool = True
    offline_timeout_secs: float = 10.0


@dataclass
class RobotCfg:
    label: str = ""
    capabilities: tuple[str, ...] = ()


@dataclass
class AgentConfig:
    keys: KeysCfg
    uplink: UplinkCfg
    ros2: Ros2Cfg
    telemetry: TelemetryCfg
    safety: SafetyCfg
    robot: RobotCfg

    @staticmethod
    def load(path: str | None = None) -> "AgentConfig":
        if path is None:
            path = os.getenv("DEMECH_AGENT_CONFIG", "config/agent.toml")
        with open(path, "rb") as f:
            d = tomllib.load(f)

        keys = KeysCfg(**d["keys"])
        uplink = UplinkCfg(**d["uplink"])

        r = d.get("ros2", {})
        ros2 = Ros2Cfg(
            enable=r.get("enable", False),
            frame_id=r.get("frame_id", "odom"),
            base_link=r.get("base_link", "base_link"),
            max_linear=r.get("max_linear", 1.0),
            max_angular=r.get("max_angular", 1.0),
        )

        t = d.get("telemetry", {})
        telemetry = TelemetryCfg(
            log_dir=t.get("log_dir", "telemetry_logs"),
            batch_size=int(t.get("batch_size", 16)),
        )

        s = d.get("safety", {})
        safety = SafetyCfg(
            stop_on_uplink_loss=bool(s.get("stop_on_uplink_loss", True)),
            offline_timeout_secs=float(s.get("offline_timeout_secs", 10.0)),
        )

        rb = d.get("robot", {})
        caps = rb.get("capabilities", [])
        if not isinstance(caps, (list, tuple)):
            caps = []
        robot = RobotCfg(
            label=rb.get("label", ""),
            capabilities=tuple(str(c) for c in caps),
        )

        return AgentConfig(
            keys=keys,
            uplink=uplink,
            ros2=ros2,
            telemetry=telemetry,
            safety=safety,
            robot=robot,
        )
