"""Settings for gtasks -- the ONE place configuration and the environment are read.

Two kinds of values, two homes (rules/python.md -> Configuration):

- PROGRAM configuration -- non-secret knobs that describe how the program behaves
  (thresholds, feature flags, model parameters): the tracked TOML file
  `config.toml` next to this module, shipped inside the wheel. A deployment may
  point `GTASKS_CONFIG_FILE` at another file; the user may write their own knobs in
  `config.toml` of the folder `gtasks` under `$XDG_CONFIG_HOME` (else `~/.config`); a developer
  may override knobs in the untracked `local/config.toml`.
- ENVIRONMENT configuration -- what differs between machines and deployments
  (hosts, input and build roots, credentials): environment variables, read from
  the process and from the untracked `local/.env`.

Precedence, highest first: explicit keyword arguments (tests) > environment
variables > `local/.env` > `local/config.toml` > the config file of the user > `GTASKS_CONFIG_FILE`
or the shipped `config.toml` > the field defaults below. Nothing outside this module
reads `os.environ` or opens a configuration file.
"""

import os
from functools import lru_cache
from pathlib import Path

from pydantic_settings import (
    BaseSettings,
    PydanticBaseSettingsSource,
    SettingsConfigDict,
    TomlConfigSettingsSource,
)

_SHIPPED_CONFIG = Path(__file__).resolve().with_name("config.toml")
_LOCAL_CONFIG = Path("local/config.toml")


def _user_config() -> Path:
    """The config.toml of the user: in `gtasks` under XDG_CONFIG_HOME, else under ~/.config.

    Read at each call, never at import, so the folder can move between two builds of the settings.
    """
    folder = os.environ.get("XDG_CONFIG_HOME") or str(Path("~/.config").expanduser())
    return Path(folder) / "gtasks" / "config.toml"


class Settings(BaseSettings):
    """Every knob the repository reads, typed, with a code default."""

    model_config = SettingsConfigDict(
        env_prefix="GTASKS_",
        env_nested_delimiter="__",
        env_file="local/.env",  # environment configuration; git-ignored
        env_file_encoding="utf-8",
        frozen=True,
        extra="ignore",
    )

    # -- PROGRAM configuration (config.toml) ------------------------------------
    log_level: str = "INFO"
    open_browser: bool = False
    login_wait_seconds: float = 300.0

    # -- ENVIRONMENT configuration (local/.env, process environment) -------------
    # Directories, relative to the repo root where `make` runs; a deployment sets
    # absolute paths. build/ = every built artifact (`make clean` removes it);
    # local/ = machine-local, never tracked or cleaned; inputs are wherever the
    # environment says -- the repository tracks no data, local/inputs/ is the default.
    input_dir: Path = Path("local/inputs")
    build_dir: Path = Path("build")
    local_dir: Path = Path("local")
    # The Google client file and the stored token live in the user's own folders.
    client_path: Path = Path("~/.config/gtasks/client.json").expanduser()
    token_path: Path = Path("~/.local/state/gtasks/token.json").expanduser()
    # The store of the pull, and the address of the Google Tasks API it reads.
    store_path: Path = Path("~/.local/state/gtasks/store.json").expanduser()
    tasks_api_url: str = "https://tasks.googleapis.com/tasks/v1"

    @classmethod
    def settings_customise_sources(
        cls,
        settings_cls: type[BaseSettings],
        init_settings: PydanticBaseSettingsSource,
        env_settings: PydanticBaseSettingsSource,
        dotenv_settings: PydanticBaseSettingsSource,
        file_secret_settings: PydanticBaseSettingsSource,
    ) -> tuple[PydanticBaseSettingsSource, ...]:
        """Slot the program-configuration files below the environment sources."""
        config_file = Path(os.environ.get("GTASKS_CONFIG_FILE", _SHIPPED_CONFIG))
        program_config = TomlConfigSettingsSource(
            settings_cls,
            # later file wins; missing files are skipped
            toml_file=(config_file, _user_config(), _LOCAL_CONFIG),
        )
        return (init_settings, env_settings, dotenv_settings, program_config, file_secret_settings)

    @property
    def outputs_dir(self) -> Path:
        """The end products; removed by `make clean`."""
        return self.build_dir / "outputs"

    @property
    def state_dir(self) -> Path:
        """Interim results and artifacts of any step, when a step needs them."""
        return self.local_dir / "state"

    @property
    def dist_dir(self) -> Path:
        """Wheel and sdist from `make dist`."""
        return self.build_dir / "dist"

    @property
    def reports_dir(self) -> Path:
        """Coverage, lint and profiling reports."""
        return self.build_dir / "reports"


@lru_cache
def get_settings() -> Settings:
    """Return the process-wide settings, constructed once. Tests clear the cache."""
    return Settings()
