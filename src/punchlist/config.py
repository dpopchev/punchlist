"""Settings for punchlist -- the ONE place configuration and the environment are read.

Two kinds of values, two homes (rules/python.md -> Configuration):

- PROGRAM configuration -- non-secret knobs that describe how the program behaves
  (thresholds, feature flags, model parameters): the tracked TOML file
  `config.toml` next to this module, shipped inside the wheel. A deployment may
  point `PUNCHLIST_CONFIG_FILE` at another file; the user may write their own knobs in
  `config.toml` of the folder `punchlist` under `$XDG_CONFIG_HOME` (else `~/.config`); a developer
  may override knobs in the untracked `local/config.toml`.
- ENVIRONMENT configuration -- what differs between machines and deployments
  (hosts, input and build roots, credentials): environment variables, read from
  the process and from the untracked `local/.env`.

Precedence, highest first: explicit keyword arguments (tests) > environment
variables > `local/.env` > `local/config.toml` > the config file of the user >
`PUNCHLIST_CONFIG_FILE` or the shipped `config.toml` > the field defaults below. Nothing outside
this module reads `os.environ` or opens a configuration file.
"""

import os
import tomllib
from enum import StrEnum
from functools import lru_cache
from pathlib import Path

from pydantic import Field, ValidationError
from pydantic_settings import (
    BaseSettings,
    DotEnvSettingsSource,
    EnvSettingsSource,
    PydanticBaseSettingsSource,
    SettingsConfigDict,
    TomlConfigSettingsSource,
)

_SHIPPED_CONFIG = Path(__file__).resolve().with_name("config.toml")
_LOCAL_CONFIG = Path("local/config.toml")
_LOCAL_ENV = "local/.env"
_PREFIX = "PUNCHLIST_"


class LogLevel(StrEnum):
    """The names logging takes as a level, in capitals; any other word is no log level."""

    NOTSET = "NOTSET"
    DEBUG = "DEBUG"
    INFO = "INFO"
    WARNING = "WARNING"
    WARN = "WARN"
    ERROR = "ERROR"
    FATAL = "FATAL"
    CRITICAL = "CRITICAL"


class AfterDone(StrEnum):
    """Where the selection stands after x moves a task between the open and the completed ones.

    `stay` keeps it on the row, so the task that takes that row is selected; `follow` takes it
    with the task. Any other word is no value of the setting `after_done`.
    """

    STAY = "stay"
    FOLLOW = "follow"


class ConfigError(Exception):
    """A setting that cannot be read: where it is written and what is wrong with it.

    `where` is the path of a file or the name of an environment variable; the text of the error
    is the one line for the console, `where: what`.
    """

    def __init__(self, where: str, what: str) -> None:
        super().__init__(f"{where}: {what}")
        self.where = where
        self.what = what


def _xdg_folder(variable: str, fallback: str) -> Path:
    """The folder the variable names when it is an absolute path, else `fallback` of the home.

    An unset or empty variable, and a relative one -- the XDG rule calls it invalid and has it
    ignored -- give the folder under the home folder. Read at each call, never at import.
    """
    value = os.environ.get(variable, "")
    if value and Path(value).is_absolute():
        return Path(value)
    return Path("~").expanduser() / fallback


def _config_folder() -> Path:
    """The config folder of the user: XDG_CONFIG_HOME, else ~/.config."""
    return _xdg_folder("XDG_CONFIG_HOME", ".config")


def _state_folder() -> Path:
    """The state folder of the user: XDG_STATE_HOME, else ~/.local/state."""
    return _xdg_folder("XDG_STATE_HOME", ".local/state")


def _data_folder() -> Path:
    """The data folder of the user: XDG_DATA_HOME, else ~/.local/share."""
    return _xdg_folder("XDG_DATA_HOME", ".local/share")


def _client_path() -> Path:
    return _config_folder() / "punchlist" / "client.json"


def _token_path() -> Path:
    return _state_folder() / "punchlist" / "token.json"


def _store_path() -> Path:
    return _data_folder() / "punchlist" / "store.json"


def _user_config() -> Path:
    """The config.toml of the user: in `punchlist` under the config folder of the user."""
    return _config_folder() / "punchlist" / "config.toml"


def editor_command() -> str:
    """The command of the editor of the notes: the variable EDITOR as it is set, read at each call.

    It is empty when the variable is not set. The variable VISUAL is not read, and the editor is
    no setting of punch: it is the one of the shell, as the criterion of the notes names it.
    """
    return os.environ.get("EDITOR", "")


def _program_files() -> tuple[Path, Path, Path]:
    """The files of program configuration, the highest first: local, of the user, deployed."""
    deployed = Path(os.environ.get("PUNCHLIST_CONFIG_FILE", _SHIPPED_CONFIG))
    return _LOCAL_CONFIG, _user_config(), deployed


def _toml_source(settings_cls: type[BaseSettings], path: Path) -> TomlConfigSettingsSource:
    """Read one config file as a source; raise ConfigError naming the path when it is no TOML."""
    try:
        return TomlConfigSettingsSource(settings_cls, toml_file=path)
    except (tomllib.TOMLDecodeError, UnicodeDecodeError) as error:
        raise ConfigError(str(path), f"not valid TOML: {error}") from error


class Settings(BaseSettings):
    """Every knob the repository reads, typed, with a code default."""

    model_config = SettingsConfigDict(
        env_prefix="PUNCHLIST_",
        env_nested_delimiter="__",
        env_file=_LOCAL_ENV,  # environment configuration; git-ignored
        env_file_encoding="utf-8",
        frozen=True,
        extra="ignore",
    )

    # -- PROGRAM configuration (config.toml) ------------------------------------
    log_level: LogLevel = LogLevel.INFO
    open_browser: bool = False
    login_wait_seconds: float = 300.0
    after_done: AfterDone = AfterDone.STAY
    show_completed: bool = True

    # -- ENVIRONMENT configuration (local/.env, process environment) -------------
    # Directories, relative to the repo root where `make` runs; a deployment sets
    # absolute paths. build/ = every built artifact (`make clean` removes it);
    # local/ = machine-local, never tracked or cleaned; inputs are wherever the
    # environment says -- the repository tracks no data, local/inputs/ is the default.
    input_dir: Path = Path("local/inputs")
    build_dir: Path = Path("build")
    local_dir: Path = Path("local")
    # The Google client file, the stored token and the store live in the user's own folders,
    # found when the settings are built: the client file under the config folder, the token
    # under the state folder, the store under the data folder of the user.
    client_path: Path = Field(default_factory=_client_path)
    token_path: Path = Field(default_factory=_token_path)
    # The store of the pull, and the address of the Google Tasks API it reads.
    store_path: Path = Field(default_factory=_store_path)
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
        # one source per file, the highest first; a missing file holds nothing
        program_config = tuple(_toml_source(settings_cls, path) for path in _program_files())
        return (init_settings, env_settings, dotenv_settings, *program_config, file_secret_settings)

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


def _written_in(field: str) -> str:
    """Where the highest source holding the field writes it: a variable name or a path."""
    if field in EnvSettingsSource(Settings)():
        return f"{_PREFIX}{field.upper()}"
    if field in DotEnvSettingsSource(Settings)():
        return _LOCAL_ENV
    for path in _program_files():
        if field in TomlConfigSettingsSource(Settings, toml_file=path)():
            return str(path)
    return "the defaults of punch"


def _unreadable_setting(error: ValidationError) -> ConfigError:
    """The ConfigError of the first setting the error names, one line for the console."""
    first = error.errors()[0]
    field = str(first["loc"][0])
    return ConfigError(_written_in(field), f"the setting {field} cannot be read: {first['msg']}")


@lru_cache
def get_settings() -> Settings:
    """Return the process-wide settings, constructed once. Tests clear the cache.

    Raises ConfigError, naming where it is written, for a config file that is no TOML or no text
    and for a value of the wrong type; a failure is never cached.
    """
    try:
        return Settings()
    except ValidationError as error:
        raise _unreadable_setting(error) from error
