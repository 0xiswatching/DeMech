from dataclasses import dataclass
import tomllib, os
@dataclass
class KeysCfg: key_file: str
@dataclass
class UplinkCfg: url: str
@dataclass
class Ros2Cfg: enable: bool=False; frame_id: str='odom'; base_link: str='base_link'; max_linear: float=1.0; max_angular: float=1.0
@dataclass
class AgentConfig:
    keys: KeysCfg; uplink: UplinkCfg; ros2: Ros2Cfg
    @staticmethod
    def load(path: str|None=None):
        if path is None: path=os.getenv('DEMECH_AGENT_CONFIG','config/agent.toml')
        with open(path,'rb') as f: d=tomllib.load(f)
        r=d.get('ros2',{})
        return AgentConfig(keys=KeysCfg(**d['keys']), uplink=UplinkCfg(**d['uplink']), ros2=Ros2Cfg(**{'enable':r.get('enable',False),'frame_id':r.get('frame_id','odom'),'base_link':r.get('base_link','base_link'),'max_linear':r.get('max_linear',1.0),'max_angular':r.get('max_angular',1.0)}))
