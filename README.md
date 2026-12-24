# punchlist

Offline TUI for Google Tasks.

## Settings

punch reads its settings from `config.toml` in the folder `punchlist` under `$XDG_CONFIG_HOME`
(`~/.config/punchlist/config.toml` when the variable is unset, empty or not an absolute path). A key
you leave out keeps its shipped default:

```toml
log_level = "INFO"
open_browser = false
login_wait_seconds = 300.0
```

The order, highest first: the environment variables (`PUNCHLIST_LOG_LEVEL`, `PUNCHLIST_OPEN_BROWSER`,
`PUNCHLIST_LOGIN_WAIT_SECONDS`), the file `local/.env`, the file `local/config.toml` of the working
folder, your config file, the file `PUNCHLIST_CONFIG_FILE` names or the shipped one, and the defaults.

A config file that is no TOML, or a value of the wrong type in a file or a variable, ends punch
with one line that names the file or the variable and the setting, and exit status 1.

## Files

The Google client file is `client.json` in the same folder `punchlist` under `$XDG_CONFIG_HOME`
(`~/.config/punchlist/client.json` when the variable is unset, empty or not an absolute path).
`PUNCHLIST_CLIENT_PATH`, or `client_path` in your config file, names another file.

The stored login `token.json` is in the folder `punchlist` under `$XDG_STATE_HOME`
(`~/.local/state/punchlist` when the variable is unset, empty or not an absolute path). The store
`store.json` of the pull is in the folder `punchlist` under `$XDG_DATA_HOME`
(`~/.local/share/punchlist` when the variable is unset, empty or not an absolute path).
`PUNCHLIST_TOKEN_PATH` and `PUNCHLIST_STORE_PATH`, or `token_path` and `store_path` in your config
file, name other files.

A store left under the state folder by an earlier version is neither read nor written: run
`punch pull` again to store your task lists.
