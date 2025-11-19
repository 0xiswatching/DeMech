from dataclasses import dataclass
import tomllib, os

@dataclass
class KeysCfg:
    key_file: str

@dataclass
class UplinkCfg:
    url: str

@dataclass
class Ros2Cfg:
    enable: bool

@dataclass
class AgentConfig:
    keys: KeysCfg
    uplink: UplinkCfg
    ros2: Ros2Cfg

    @staticmethod
    def load(path: str = None):
        if path is None:
            path = os.getenv("DEMECH_AGENT_CONFIG", "config/agent.toml")
        with open(path, "rb") as f:
            d = tomllib.load(f)
        return AgentConfig(
            keys=KeysCfg(**d["keys"]),
            uplink=UplinkCfg(**d["uplink"]),
            ros2=Ros2Cfg(**d.get("ros2", {"enable": False})),
        )
