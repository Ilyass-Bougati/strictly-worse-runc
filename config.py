from pathlib import Path
from pydantic import BaseModel, ConfigDict

class Config(BaseModel):
    model_config = ConfigDict(extra="forbid")

    hostname: str = "py-container"
    rootfs: str = "fs"
    cwd: str = "/"
    command: list[str] = ["/bin/bash"]
    env: dict[str, str] = {}
    cgroup: dict[str, str] = {}

    @property
    def cgroup_path(self) -> Path:
        return Path("/sys/fs/cgroup") / self.hostname

def load_config(path: str = "config.json") -> Config:
    return Config.model_validate_json(Path(path).read_text())