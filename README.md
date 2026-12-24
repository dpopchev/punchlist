# gtasks

Offline TUI for Google Tasks.

## Settings

gtasks reads its settings from `config.toml` in the folder `gtasks` under `$XDG_CONFIG_HOME`
(`~/.config/gtasks/config.toml` when the variable is unset or empty). A key you leave out keeps
its shipped default:

```toml
log_level = "INFO"
open_browser = false
login_wait_seconds = 300.0
```

The order, highest first: the environment variables (`GTASKS_LOG_LEVEL`, `GTASKS_OPEN_BROWSER`,
`GTASKS_LOGIN_WAIT_SECONDS`), the file `local/.env`, the file `local/config.toml` of the working
folder, your config file, the file `GTASKS_CONFIG_FILE` names or the shipped one, and the defaults.
