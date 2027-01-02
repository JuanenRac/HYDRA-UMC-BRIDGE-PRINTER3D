# Changelog

All notable changes to this project are documented here.

## [Unreleased]

- **A switched-off global stop is said at start:** when the local configuration switches it off (`[global_stop] enabled = false` in the configuration file, or `HYDRA_UMC_PRINTER3D_GLOBAL_STOP`), the bridge writes a warning as it starts that it will not obey a global stop. The setting of the installation is respected: nothing is changed or overwritten. Note for existing installations: a setting kept from before stays off until you switch it on.

## [0.3.1] - The global stop is obeyed as shipped and a start needs an empty bed

- Documentation: the server now announces the global stop as it comes (`HYDRA_UMC_SAFETY_PUBLISH_STOP=0` turns that off), while its MQTT bridge is on (off by default).
- **Obeying the global stop is now the factory setting:** the bridge follows the announcement of the server without being asked; `HYDRA_UMC_PRINTER3D_GLOBAL_STOP` set to `0`, `false`, `no` or `off` switches it off. In the service file `[global_stop] enabled` is `true` when not given and in the example; a file that says `enabled = false` keeps it off. Where no stop is announced nothing is refused (unless the strict switch is on); a warning in the log says the state of the stop is unknown. With the access list of the broker on, allow the user of the bridge to subscribe to `hydra/swarm/safety/estop`. Not tried with a real printer.
- **The empty-bed confirmation is now required from the factory:** every `cmd/start` needs `"bed_clear": true`. Whoever sends starts has to add the field, or set `[gate] require_bed_clear = false` to start as before. This is a confirmation by the sender, not a sensor on the bed.
- **A printer that goes silent is no longer shown as printing:** with the websocket on, no message for `silence_timeout_seconds` (30 by default, 0 turns it off) counts as a lost connection. Tested with a fake socket, never with a printer.
- **A confirmation that the bed is empty, if you want it:** with `[gate] require_bed_clear = true` a `cmd/start` needs `"bed_clear": true`. Off by default.
- **A command that was not answered in time says so:** the answer states that it may have been carried out, instead of only `Moonraker unreachable`.
- **An ABORT on `cmd/job` is always answered with its own text:** it no longer depends on the key it carries, on the key store or on the printer.
- **Endless ages are refused:** `max_age_seconds` of the cell file and `reconnect_seconds` set to `inf` or `nan` stop the service at load.
- A file name that is not a valid G-code name is refused before it is used against Moonraker.
- **A stop that arrives late still stops:** with signed commands on, an ABORT whose signature is good is acted on even after it has expired, and each one is logged as a warning that starts with `AUDIT`; any other expired job and a bad signature are refused as before. This comes with the SDK release 0.8.0.4: every reference to HYDRA-UMC-SDK in this repository names the tag v0.8.0.4. Tested with fakes, never with a machine.
- **The signed commands switch is obeyed:** with `HYDRA_UMC_PRINTER3D_SIGNED_COMMANDS=yes` every `cmd/job` must be signed with the key in `HYDRA_UMC_PRINTER3D_COMMAND_KEY_FILE`, and without a usable key the bridge does not start. Before, the switch was accepted and unsigned jobs still ran. It stays off by default.
- Repository structure: the number of automated tests shown in the tree and in the picture is the current one (363).
- READMEs: the number of automated tests is the one of the last run on GitHub (363).

### Fixed

- **The emergency stop no longer waits behind a slow pause or cancel:** `cmd/emergency_stop` (and `cmd/stop` when it is set to mean it) is handled apart from every other command.

## [0.3.0] - Stop from the server acts and more limit tests

- The documents say that the maintainer has moved a real 3D printer through this bridge (details of that run not recorded); the hardware evidence is now `bench`.

### Added

- Deterministic tests of exact limits and failures: the verdict of a command (only a boolean `true` allows), the cut of the job key at its limit, the execution and fleet messages (time that is a boolean, a float or text), the limits of the heartbeat interval, the artifact inspection (empty file, zero or negative allowance, case of the names, edge of the preview window) and the profile match with an identifier that is not text.

### Changed

- The SDK is pinned to its release 0.8.0.2: every reference to HYDRA-UMC-SDK in this repository names the tag v0.8.0.2.
- The copy of the document policy takes the canonical text of the SDK: a `package.json` that does not hold what is expected is refused with a message instead of raising.
- The lock of the shared tools records the current text of the shared files.
- The lock of the shared tools records the current text of `tools/status_lights.py` and `tools/universal_readme_check.py`.
- The name and e-mail of the author are now in the file headers.

### Fixed

- **The `stop` that the server sends now stops the print:** it cancels it (`HYDRA_UMC_PRINTER3D_STOP_ACTION=emergency_stop` makes it the emergency stop), on the lane of the stops, and answers on `cmd/stop/result`. Before, the bridge ignored it without an answer. Tested with fakes, never with a printer.

## [0.2.9] - Pinned to SDK 0.8.0.1 and shared tooling refresh

- **The SDK is pinned to its release 0.8.0.1:** every reference to HYDRA-UMC-SDK in this repository (dependency pins, workflow downloads and the lock file where there is one) names the tag v0.8.0.1.
- **The shared project tool is refreshed:** `doctor` counts a CHANGELOG note written right under the version heading, and the ecosystem release check reports a clear problem when `repositories` is not a list.
- **The README is regenerated from its source:** the iOS app is listed as SwiftUI in the related repositories, in the eight languages.

- **The shared tool lock no longer names the removed workflow:** `tools/shared_tools.lock.json` drops `dashboard-dispatch.yml`, which is not part of the repository any more.

- **No workflow runs on a timer any more:** the scheduled triggers (and the notice sent to the central dashboard, where there was one) are removed, so GitHub Actions only works on the software of this repository when it changes or when a person starts it.

## [0.2.8] - Hardening and fixes

- **The SDK is pinned to its release 0.8.0.0:** every reference to HYDRA-UMC-SDK in this repository (dependency and workflows) names that tag.

- **The API key of Moonraker is never sent to another address:** a redirect was followed by default and took `X-Api-Key` with it, even to another host, and turned a `POST` into a `GET`. `moonraker.follow_redirects` is now `false` by default; set to `true`, a redirect is followed without the key when the scheme, host or port changes.

- **The coverage floor of the tests follows the measured value:** it goes from 90 to 93 percent, so a drop in the coverage of the tests is caught by the CI.

## [0.2.8]

- Successful incremental build: synchronized package metadata and `hydra-umc.project.json`.

## [0.2.7] - The SDK is pinned to its 0.7.6 release

- **The SDK is pinned to its 0.7.6 release:** the dependency line of `pyproject.toml` and the workflows name the tag `v0.7.6` instead of a commit. With a key file for the global stop, the shared guard of that release keeps the newest signed announcement it accepted on disk across restarts.
- **The signed release of the global stop is remembered across restarts:** with `HYDRA_UMC_PRINTER3D_GLOBAL_STOP_KEY_FILE`, the bridge keeps on disk the newest signed announcement it accepted and the `READY` in force, so an old signed `READY` published again after a restart ends nothing. A file that is damaged, altered or made for another key or topic keeps the bridge still until an operator removes it and restarts; when it cannot be written a `READY` is not believed; a bridge that was stopped starts stopped. Without the variable the file is in `$STATE_DIRECTORY` (systemd), else in `$XDG_STATE_HOME/hydra-umc` or `~/.local/state/hydra-umc`; in a container keep it on a volume. `HYDRA_UMC_PRINTER3D_GLOBAL_STOP_STATE_FILE` names the file. In the configuration file of the service the same is `ready_state_file` of `[global_stop]`. The SDK pin moves to the commit that carries it.
- **Only a signed release ends the global stop, when asked:** with `HYDRA_UMC_PRINTER3D_GLOBAL_STOP_KEY_FILE` (or `ready_key_file` in `[global_stop]`) every `SAFE_STOP` is obeyed as before and a `READY` counts only when the server signed it with that key. Off without a key file. It needs the SDK version that carries the signed announcement.

## [0.2.6]

- **The status table of the README shows the exact test count as confirmed:** the table is regenerated from the recorded data, so the Tests line is green for a count that was collected and that a workflow runs. The README and its seven translations are regenerated.

- **The README names the file facts of a start:** the configuration table lists `[file_facts] max_bytes` (the largest file the bridge downloads from Moonraker to compute a sha256, and the `; hydra_profile: <id>` header comment that gives the profile), the test table lists `test_file_facts.py`, the file tree names `file_facts.py`, and the test counts are current. The README and its seven translations are regenerated.

- **A start that names a sha256 or a profile can now be checked:** with the command correlation on, the bridge downloads the G-code file from Moonraker (up to `file_facts.max_bytes`, 256 MiB by default, 0 turns it off) to compute its sha256, remembers the result by file name and modification time, and reads the profile from a header comment `; hydra_profile: <id>`. A file without that comment has no profile, so a start that names one is refused.
- **Moonraker redirects can be refused:** `moonraker.follow_redirects` (true by default, which is how it always worked) set to false makes a redirect answer of Moonraker a refusal with its reason, for the readiness reading, the file check and every job command, instead of sending the request on to another address (a redirected POST becomes a GET).
- **A busy print head is no longer reported as free:** a homing, a macro or a manual move leaves the print state at standby, so the printer read as idle while the head was moving. The readiness queries (the two-request route, the one-request route and the websocket subscription) now also ask Klipper for `idle_timeout`, and a state of `Printing` makes the printer RUNNING, so a job phase that enters the printer is refused. A paused or failed print still wins; a firmware that does not report `idle_timeout` is read as before. Tests cover all three routes.
- **The README tells what writes the cell state file the bridge reads:** the `[cell_state] file` source is produced by HYDRA-UMC-SAFETY-ZONES when its zones file switches `cellState.enabled` on (off by default); without it a bridge on `file` reads `SAFE_STOP`. **The README states the URTC bootloader check correctly and points to its own honesty check:** the shared safety notice no longer says that the URTC bootloaders behind the relay take a shared-key HMAC-SHA256 (the main board verifies an Ed25519 record and an expansion board installs only an image the main board confirmed), and the status lines no longer send the reader to a check "above" that is further down. README and its seven translations regenerated.

- Successful incremental build: synchronized package metadata and `hydra-umc.project.json`.

## [0.2.5]

- **The configuration file lives in a directory of the service, and the account of the service is proved able to read it:** the unit runs as `hydra-umc-bridge-printer3d`, which cannot enter the shared `/etc/hydra-umc` (mode 0750, group of the agent), so `bridge-printer3d.toml` could not be opened there. The unit now asks systemd for `/etc/hydra-umc-bridge-printer3d` (`ConfigurationDirectory=`, mode 0750) and the default of `--config` is `/etc/hydra-umc-bridge-printer3d/bridge-printer3d.toml`. New flags: `--prepare-config` (run as root by the first `ExecStartPre`: copies the file of the earlier place once, never overwriting, never deleting; exit 0 whether it copied, kept or found nothing; `--legacy-config` names another earlier place; it also sets the directory of the service to mode 0750 with the group of the service, whichever way systemd made it, and never touches any other directory) and `--check-access` (run as the service account by the second `ExecStartPre`, and by an installer before it stops a running service: exit 0 when the file can be read, 2 with the first directory or file the account cannot open). A permission error while loading the file now names that directory. The shared `/etc/hydra-umc` is never changed. `tests/test_config_access.py` (23 tests) covers the helpers, the two flags and the text of the unit. Not run on a CM5.

- Successful incremental build: synchronized package metadata and `hydra-umc.project.json`.

## [0.2.4]

- **Comments describe what the code does, not what it used to do:** docstrings and notes in the source and the tests say the present behaviour and the reason for it. Comments only: no behaviour changes.
- **The SDK pin and the shared tools are up to date:** the SDK dependency names the newest release tag, and the shared tools are the canonical copies again.
- **The coverage job of CI checks out the same SDK release as the rest of the workflow (v0.6.4):** it still named the old release, so the tests that need the newer shared modules could not even be imported there.

- **A job or start whose first attempt left no answer can be looked up instead of refused, off by default:** with `HYDRA_UMC_PRINTER3D_IN_DOUBT_CONSULT=1` (or `in_doubt_consult=True`) a repeated key that was claimed but never answered (for example after a restart in the middle of a start) is answered with what Moonraker reports now (`in_doubt`, `machine_state`, `printer_message`) instead of "already handled", so the sender can tell a print that began from one that did not. Nothing is evaluated or started again, the reading is stored so a further repeat gets the same answer, and a printer that cannot be read leaves the repeat refused. Without the switch the repeat is refused exactly as before. Tested against the Moonraker fixture of the suite (`tests/test_in_doubt_and_correlation.py`, simulation only).

- **Answers can be matched to commands and a start can name its file, off by default:** with `HYDRA_UMC_PRINTER3D_COMMAND_CORRELATION=1` (or `command_correlation=True`) a `request_id` in a command is repeated in every answer on `cmd/<verb>/result` (`hydra_umc_sdk.command_correlation`; an invalid one refuses `cmd/job`, `cmd/start` and `cmd/resume`, never a stop), and a `cmd/start` may carry the `sha256` of the file and the `profile_id` it was prepared for: they are compared with `file_facts(filename)` before the print starts, and a value the printer cannot confirm refuses the start. Without the switch both fields are ignored as before. The bridge has no source of file facts of its own yet (Moonraker does not report a hash), so a start that names them is refused until one is given.

- **A coverage job in CI:** the suite is run under coverage (lines and branches) on every push and the job fails below a floor that does not go down.
- **The SDK pin moves from v0.5.9 to v0.6.4:** `pyproject.toml` and the workflows that check the SDK out (`ci.yml`, `simulation.yml`) name the same release, so the contract fixtures and the client the tests run against are the ones the SDK publishes today (job intake with its in-doubt policy, the CAN OTA progress contract, the release digest and the pin checker). `tools/bump_version.py` takes the shared copy with a single entry point. No bridge behaviour changes; the existing tests pass unchanged against the new release.
- **The state of the printer from one request, off by default (`HYDRA_UMC_PRINTER3D_SINGLE_REQUEST=1`):** instead of `/printer/info` and then `/printer/objects/query?print_stats=state`, the bridge asks `/printer/objects/query?webhooks&print_stats=state` once and reads the firmware state and the print state from the same answer, with the same verdicts: a firmware that is not ready is what `/printer/info` would say, a print that is running, paused or in error wins over ready, and a missing part, a refusal, garbage or a failure is OFFLINE. `tests/test_single_request.py` (7 tests, a Moonraker stand-in; the query was not tried against a real Klipper).
- **One structured log line per command, counters, and a read-only `cmd/metrics`:** every command that reaches the bridge logs one JSON line in `hydra_umc_bridge_printer3d.commands` (verb, outcome `ok`, `refused`, `failed` or `error`, duration, and the idempotency key of the job cut to 64 characters; never the payload or a file name) and is counted per verb and outcome; `cmd/metrics` answers the counters on `metrics` (not retained) and is not counted itself. `command_log.py`, `tests/test_command_log.py` (10 tests, a Moonraker stand-in).
- **The execution state also reaches the OPC UA server, with no change on its side:** next to `execution` the bridge publishes `hydra/bridges/printer3d/opcua` (not retained) in the fleet format that HYDRA-UMC-OPCUA-SERVER reads when it follows the broker (`HYDRA_UMC_OPCUA_MQTT=1`): the vehicle `printer3d` with the String nodes `Fleet/printer3d/execution` and `Fleet/printer3d/state`. It follows the same `[execution]` switch (off by default), so nothing is published unless it is on. `execution.py`, `tests/test_moonraker_ws.py`.
- **The execution state of the printer on a stable topic, for MTConnect and OPC UA (`[execution]`, off by default, read-only):** after every `state` the bridge publishes (a `cmd/status` answer, the heartbeat or the websocket) it publishes `hydra/bridges/printer3d/execution` (retained) with the MTConnect `Execution` value that goes with it: `IDLE` is `READY`, `RUNNING` is `ACTIVE`, `HOLDING` is `INTERRUPTED`, `FAULT` is `STOPPED` and anything else is `UNAVAILABLE`, so an adapter shows the printer as one more asset without parsing the state itself. `execution.py`, `tests/test_moonraker_ws.py`.
- **The bridge can announce that a print is finished and the bed is cold (`[print_complete]`, off by default, needs the websocket):** when `print_stats` goes from `printing` to `complete` and the bed has cooled to `bed_cold_celsius` (40 by default) the bridge publishes one `hydra/bridges/printer3d/event/print_complete` (QoS 1, not retained) with the file, the bed temperature and `"mode": "notify-only"`. It only announces: whoever moves an arm to take the part away keeps its own gates and its human confirmation. A bed whose temperature is unknown never counts as cold, a new print or a lost socket cancels the wait, and a print that was already complete when the bridge connected makes no event. `tests/test_moonraker_ws.py`.
- **The bridge can follow Moonraker over its websocket (`[websocket]`, off by default, read-only):** instead of asking every few seconds, the bridge subscribes to `webhooks`, `print_stats`, `extruder`, `heater_bed`, `display_status` and `virtual_sdcard` and publishes the retained `state` whenever it changes, `telemetry` (progress and temperatures, at most once per `telemetry_interval_seconds`) and, at once, a `FAULT` state on `notify_klippy_shutdown`. The state is derived with the same parsers as the polling probe, it is `OFFLINE` until the first snapshot and whenever the socket is lost, and while the socket is not healthy the polling (`cmd/status`, heartbeat) keeps working by itself; the subscriber reconnects with a delay. The socket needs the optional package `websocket-client` (`pip install "hydra-umc-bridge-printer3d[ws]"`). Nothing but the subscription is ever written to the socket. `moonraker_ws.py`, `tests/test_moonraker_ws.py`.
- **The bridge starts on its own, from one configuration file:** `python -m hydra_umc_bridge_printer3d` (or the `hydra-umc-bridge-printer3d` command) reads `/etc/hydra-umc/bridge-printer3d.toml` (`--config` or `HYDRA_UMC_BRIDGE_PRINTER3D_CONFIG` change it, `--check` only validates it) with the Moonraker URL, the MQTT broker, where the state of the cell comes from (a file that is missing, unknown or stale is `SAFE_STOP`; the default is a fixed `INHIBITED`), the idempotency file, the global stop, the limits of the transport and the heartbeat. A key the service does not know is refused, the optional safeguards are off unless the file switches them on, and the MQTT credentials and the Moonraker API key stay in the environment. `docs/deploy/hydra-umc-bridge-printer3d.service` is a hardened systemd unit that does nothing without a valid file, and `docs/deploy/bridge-printer3d.example.toml` documents every key. `tests/test_service.py`.
- **The state of the printer can be published on a timer (`HYDRA_UMC_PRINTER3D_HEARTBEAT_S`, off by default):** with a number of seconds (1 to 3600; anything else means off) the bridge reads Moonraker that often and publishes the retained `state` the way `cmd/status` does, so a consumer sees a fresh `observed_at` between two commands. A reading or a publication that fails is counted and logged and the next round still runs. `heartbeat.py`, `run_forever(heartbeat_interval_s=...)`, `tests/test_heartbeat.py` (11 tests).
- **The answer to a command is published at least once (QoS 1):** every `cmd/<verb>/result` message, including the refusals, now goes out with QoS 1 like the other bridges (`RESULT_QOS`), so a caller on a flaky link still gets it; the retained `state` stays at QoS 0. `tests/test_result_qos.py` (5 tests).
- **README: the platform statement:** a note says that where the README speaks of the CM5 it means the pilot bench that runs today, and that the target platform of HYDRA-UMC, an NVIDIA Jetson Orin NX 16 GB, is a design that has not been built or tested.
- **The tests have a coverage floor of 94 %:** `tools/coverage_floor.json` holds the measured line and branch coverage of the bridge, rounded down (94.8 % measured in the CI environment), and `python tools/hydra_project_tool.py coverage` warns when it falls below it (a warning, not a CI check). Tooling only: no behaviour changes.

- Successful incremental build: synchronized package metadata and `hydra-umc.project.json`.

## [0.2.3] - A visible simulation bench: the workflow "Simulation bench" runs the emulators and fakes of the bridge without hardware on every push, by hand and once a week; docs/SIMULATION.md says what it exercises and what it cannot show. (and 1 more changes)

- **A visible simulation bench:** the workflow "Simulation bench" runs the emulators and fakes of the bridge without hardware on every push, by hand and once a week; `docs/SIMULATION.md` says what it exercises and what it cannot show.

- **The build test of the repository compiles only on CI or when allowed:** for the stacks that compile (`rust`, `go`, `android`, `flutter`, `firmware-c`), `tools/build_test.py` prints `BUILD_TEST=SKIPPED` with exit status 2 on a plain PC, never a pass; `ALLOW_LOCAL_BUILD=1` allows it and a CI runner always may. The `python` and `node` stacks are not locked.

## [0.2.2] - The global stop guard comes from the shared SDK and the MQTT transport has optional limits, off by default

- **The guard of the global stop comes from the shared SDK:** the bridge no longer carries its own copy of `global_stop`; it imports `GlobalStopGuard`, `GlobalStopSettings` and `follow_on_connect` from `hydra_umc_sdk.global_stop`, so every bridge refuses moving commands under the same rule. The environment variables and the `[global_stop]` table are unchanged.

- **Limits of the MQTT transport, off by default:** with `HYDRA_UMC_PRINTER3D_HARDENED=1` (and the optional `HYDRA_UMC_PRINTER3D_MAX_QUEUE`, `..._MAX_PAYLOAD_BYTES`, `..._CONNECT_BACKOFF_FACTOR`, `..._CONNECT_MAX_DELAY_SECONDS` and `..._CONNECT_JITTER`) the queue of waiting commands is bounded (the oldest waiting command is dropped, the stop lane is never bounded), the size of a payload is capped (stop verbs are exempt) and the first connection retries with exponential backoff and jitter. With nothing set, nothing changes.

## [0.2.1] - A bridge that can follow the global stop of the server and a transport tested against a real broker

- **The bridge can follow the global stop of the server, off by default:** with `HYDRA_UMC_PRINTER3D_GLOBAL_STOP=1` it subscribes to the retained announcement on `hydra/swarm/safety/estop` (`HYDRA_UMC_PRINTER3D_GLOBAL_STOP_TOPIC` changes the topic) and, while the last message says `SAFE_STOP`, says anything but `READY` or cannot be read, `cmd/resume`, `cmd/start` and `cmd/job` (an abort passes) are refused with the reason in the answer; stops and read-only requests keep working and only `READY` ends it. `HYDRA_UMC_PRINTER3D_GLOBAL_STOP_STRICT=1` also refuses until the first announcement has been heard. Without the switch nothing changes. `tests/test_global_stop.py` covers the guard and the refusals, `tests/test_global_stop_broker.py` runs them against a real broker on a free local port (the announcement is delivered at QoS 0, 1 and 2, a retained stop is obeyed at connect, an unreadable one fails closed).

- **The MQTT transport is tested against a real broker:** `tests/test_broker_integration.py` starts a `HYDRA-UMC-MQTT-BROKER` on a free local port and runs the bridge through the shared client: the retained availability, a command answered at QoS 0, 1 and 2, a retained command that is only a replay, messages published at each QoS, the last will after an unclean loss of the link and the way back after the broker went down and up. It skips itself when node, `paho-mqtt` or the installed broker (`HYDRA_UMC_TEST_BROKER_DIR`, default the folder next to this one) are missing.

## [0.2.0] - The universal README and its check in the CI

- **README in the universal layout:** the README and its seven translations follow the layout that the four families share (22 sections in a fixed order), with an architecture picture and a repository-structure picture drawn from `docs/architecture.json` and `docs/structure.json`; the CI validator checks both pictures and the file tree. Where the repository has a service or an MQTT transport, the README now says how to start it and which environment variables it reads.

- **The layout of the README is checked in the CI:** the validator runs `tools/universal_readme_check.py` and lists, as a warning, what differs from the universal layout of the README.

## [0.1.9] - The MQTT transport comes from the SDK and pinned to SDK 0.3.6

- Building no longer changes the version; raising it is the explicit `bump` command (`python tools/hydra_project_tool.py bump`). The build scripts only report the version they built, and CI fails if a build script runs a bump.
- **The MQTT transport comes from the SDK.** Connecting with retries, the publish record and the message dispatcher are the shared `hydra_umc_sdk.bridge_transport` of SDK 0.3.6 instead of a copy of their own; what is specific to this bridge (its topics and what it does with a message) stays here, and its tests are unchanged.

- **Pinned to SDK 0.3.6** (dependency and contract checkout in CI). From this version the shared bridge gate fails closed: a productive job is refused when the bridge did not pass the state it read from its machine. The bridge passes what Moonraker reported.
- The banner follows the animated style of the ecosystem banners, with the name, the kind and the technologies of the project.
- Added `tools/hydra_project_tool.py`: the same `validate`, `test`, `version`, `status` and `bump` commands in every repository. The checks run with `HYDRA_UMC_CI=1` and fail if the version changes; only `bump` changes it.
- The SDK is now fetched at a release tag instead of the main branch, so a change of the SDK cannot break this repository by itself.
- Successful incremental build: synchronized package metadata and `hydra-umc.project.json`.

## [0.1.8]

- Successful incremental build: synchronized package metadata and `hydra-umc.project.json`.
- The licence is written as GPL-3.0-or-later in every header and in the package metadata.

## [0.1.7] - Maturity lowered to functional

- Maturity is functional: the code, tests and documentation are in place, but nothing here has been verified on real hardware yet, so the manifest no longer claims the established level.

## [0.1.6] - A hostile payload can no longer stop the bridge, a stop never waits, and the answers say what was done

- **The loop survives anything a client sends.** A deeply nested JSON (a few kilobytes of `[` raised `RecursionError`, which escaped and ended `loop_forever()`), a payload larger than 16 KiB, an unreadable payload and any unexpected failure while handling a message are now answered with a refusal on the verb's result topic. Nothing a message does can end the loop.
- **A stop never waits.** Messages are handled off the network thread; `cmd/pause`, `cmd/cancel` and the new `cmd/emergency_stop` have a lane of their own, so a slow Moonraker answering a start or a status request does not delay them.
- **New `cmd/emergency_stop`.** Calls Moonraker's `POST /printer/emergency_stop` (Klipper M112: heaters and motors off at once). It is never gated and never deduplicated; a `FIRMWARE_RESTART` afterwards stays a human decision.
- **One idempotency key space per verb.** Asking the gate with `cmd/job` and then starting with the same job (the same key) used to answer the start with the gate's stored "allowed" and never reach Moonraker. Keys are now `job:<key>` and `start:<key>`. A failure after a key was claimed leaves an explicit "could not be handled" answer for that key instead of a silent "already handled".
- **`cmd/job` answers say what they are.** The result carries `"mode": "gate-only"`; an `ABORT` through that topic says `"forwarded": false` and that nothing was stopped, and points to `cmd/cancel` and `cmd/emergency_stop`.
- **Moonraker API key.** `MoonrakerProbe` and `MoonrakerJobControl` take an `api_key` (the bridge reads `MOONRAKER_API_KEY` when none is given) and send it as `X-Api-Key`. A 401 or 403 is reported as refused credentials instead of "unreachable".
- **Safer start.** The file name is checked by path components (a legitimate `part..v2.gcode` is no longer refused; `..` and `.` components, a leading `/` or `~`, backslashes, control characters and anything that is not a G-code file are), and Moonraker must know the file (`/server/files/metadata`) or no start is sent. A Moonraker URL with a query or a fragment is refused.
- **Klippy `startup` is `OFFLINE`**, not `FAULT`: it is the normal, brief state after a `FIRMWARE_RESTART`.
- **A retained state can be judged.** `state` carries `observed_at` (epoch milliseconds); `availability` is `online` once connected and the broker publishes `offline` (Last Will) when the bridge dies; the reconnect delay is bounded.
- **paho-mqtt.** The client uses the version 2 callback API (`mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, ...)`), which also starts with paho-mqtt 2.0; the extra now requires `paho-mqtt>=2.1,<3`.
- `inspect_artifact()` accepts an optional `max_bytes` and refuses a larger file instead of hashing it.
- `LICENSE` now carries the complete GPL-3.0-or-later text; the unused `subprocess` import of `tools/ci_validate.py` is gone.
- README (all eight languages) and `docs/` updated: test counts and test file list, the Spanish, German, French, Italian, Japanese, Chinese and Portuguese introductions no longer say the bridge only reads, the HYDRA-UMC-SERVER path that does not exist is no longer drawn, and the artifact commands show `python3` as well as `py`.
- 23 new tests (`tests/test_hardening.py`).

## [0.1.5] - Connects to a broker that demands credentials: user, password and TLS from the environment

- The MQTT client now takes its credentials and TLS from the environment of the service (`HYDRA_MQTT_USERNAME`, `HYDRA_MQTT_PASSWORD` or `HYDRA_MQTT_PASSWORD_FILE`, `HYDRA_MQTT_TLS_CA`) through `hydra_umc_sdk.mqtt_connection`, so it can reach a production HYDRA-UMC-MQTT-BROKER, which refuses anonymous clients and evaluates its ACL for the identity of the credential.
- An explicit `username`/`password` argument still wins, and a password without a user name is refused.
- The client ID must start with the `clientIdPrefix` of the bridge's credential.
- New `tests/test_mqtt_environment.py` (a fake paho client, so it runs without paho-mqtt) proves that the environment credentials and the CA reach the client, that the explicit ones win, that nothing set is an anonymous plain connection, and that a lonely password is refused.

## [0.1.4] - A repeated idempotency key never starts a second print

- **Idempotency keys.** `PrinterMqttBridge` accepts an `IdempotencyStore` from HYDRA-UMC-SDK. A `cmd/start` begins a real print: QoS 1 may deliver it twice and a client may retry it, and the repeat started the print again. Now the first time a key arrives the command runs and its answer is kept; a repeat gets that answer and nothing is sent to Moonraker. The same holds for `cmd/job`.
- Four new tests (tests/test_idempotency.py).

## [0.1.3] - configurable MQTT authentication, and a retained command can no longer replay as a live one

- **.** `run_forever` had no way to authenticate against
  HYDRA-UMC-MQTT-BROKER's own real, opt-in `MQTT_AUTH_JSON` username/
  password CONNECT authentication - a broker deployed with credentials
  required was simply unreachable from this bridge. New optional
  `username`/`password` keyword arguments call paho-mqtt's own
  `username_pw_set()`; a `password` given without a `username` is
  rejected outright rather than silently connecting unauthenticated.
- **.** `on_connect`'s `subscribe("cmd/#")` makes the broker replay
  every currently-retained message on that wildcard immediately - on
  *every* reconnect, not just once at startup. A retained `cmd/start` or
  `cmd/resume` would otherwise re-start or re-resume a real print job
  with no new operator intent behind it, every single time this bridge
  reconnects. `handle_message()` now takes a `retained` flag and ignores
  any retained delivery before it ever reaches Moonraker; `on_message()`
  passes the real MQTT message's own `.retain` flag through.
- 8 new tests (4 confirming `cmd/start`/`cmd/resume`/`cmd/cancel` never
  reach the real local Moonraker fixture server when retained, plus the
  same auth/retain-passthrough coverage as sibling bridges), confirmed to
  fail against the pre-fix code (7 real failures) via a local revert of
  just `mqtt_transport.py`, tests kept. 72/72 `unittest` cases pass
  (`python tools/build_test.py`, up from 64).

## [0.1.2] - stale gate reuse, non-object JSON roots, unconfirmed POSTs

- `refresh_status` cached its result in `_last_status` with no
  expiry, and `cmd/resume`, `cmd/start` and `cmd/job` all reused that stale
  reading (`self._last_status or self.refresh_status()`) instead of
  fetching current readiness. A printer that changed state seconds after
  the last `cmd/status` fetch was still gated against the old reading.
  Fixed: every command now calls `refresh_status()` unconditionally right
  before deciding, exactly like CNC/LASER's own per-command refresh; the
  cache field is gone.
- `parse_info` and `parse_print_stats` called `payload.get(...)`
  assuming a JSON object root. Valid JSON whose root is a bare array,
  string, number, bool or null - a real possibility from a misconfigured
  proxy or an unrelated service on the same host/port - raised
  `AttributeError`, an exception `_get()`'s own except clause never
  catches (it only catches transport/JSON-decode errors, not "valid JSON,
  wrong shape"), crashing the call instead of failing closed like every
  other malformed-response case already does. Fixed: both now check
  `isinstance(payload, dict)` before touching it.
- `MoonrakerJobControl`'s POST-based job commands treated a bare
  HTTP 200 as Moonraker's own confirmation. A misconfigured proxy,
  captive portal, or unrelated service on the same host/port could all
  answer 200 with a body that never came from Moonraker at all. Fixed:
  the response body is now parsed and checked against Moonraker's
  documented `{"result": "ok"}` contract for these endpoints before the
  command is reported as accepted - the same real-response-shape
  discipline `parse_info()`/`parse_print_stats()` already apply to
  Moonraker's read endpoints.
- Fixed a latent bug in this suite's own HTTP fixture: `override or
  default` silently discarded a deliberately-empty (`b""`) override
  response body because it is falsy in Python, hiding exactly the "HTTP
  200 with an unexpected body" case needed to exercise. Replaced
  with an explicit `is not None` check everywhere the fixture applies an
  override.
- **(docs):** `SLICER_ARTIFACT_COMPATIBILITY.md` and
  `PRINT_PROFILE_BOUNDARY.md` described "no printer contact" and
  "future...printer-control capability" as if that applied to the whole
  bridge, when `MoonrakerJobControl` already sends real, gated
  start/pause/resume/cancel commands to Moonraker today. Reworded both to
  scope those claims to artifact/profile inspection specifically, link to
  the real (separate, already-implemented, already-gated) command-dispatch
  module by name, and spell out precisely what remains genuinely
  unimplemented (profile compatibility never gates a start) versus merely
  unvalidated against real hardware (every test of that path runs against
  this repo's own HTTP fixture, never a physical printer).

## [0.1.1] - Real phase gating and a real envelope fix

- **Fixed a real START-via-ABORT gating bug (P0):** `evaluate_job()` (the shared gate `PrinterBridge.plan()` calls)
  deliberately always allows `JobPhase.ABORT`, "so that an external
  integration can request a controlled stop" - correct for a STOP-class
  action, but `MoonrakerJobControl.start_job()` reused that same generic
  gate for a START-class action. Reproduced: a `BridgeJob` carrying
  `phase=ABORT`, even built from a real `SAFE_STOP`/`FAULT` machine
  state, sailed through as `allowed=True`, and `start_job()` then
  actually POSTed `/printer/print/start` - starting a NEW print in
  response to what was labeled a request to STOP. Fixed: `start_job()`
  now refuses any job whose `phase` is not `PROCESS` before the shared
  gate is ever consulted.
- **Fixed a real Moonraker envelope-unwrapping bug (P1):** `parse_print_stats()`
  looked for `status` directly on the outer HTTP response instead of
  unwrapping Moonraker's own real `result` envelope first
  (`{"result": {"status": {"print_stats": {...}}}}` - moonraker.readthedocs.io,
  unlike `parse_info()` just above it, which already unwrapped `result`
  correctly). A perfectly healthy standby printer was reported OFFLINE
  with "missing print_stats". Every test fixture in this repo's own
  suite also used the wrong (unwrapped) shape, which is why this went
  unnoticed - none of them exercised the real wire format. Fixed the
  parser and every fixture; added a direct regression test against the
  real envelope shape.
- 5 tests added/updated (56 total, up from 53) - `python -m unittest
  discover -s tests`: all passing.
- **Fixed a missing translation section:** the English README's own
  "artifact/profile match is still evidence, never permission to print"
  paragraph, linking `docs/PRINT_PROFILE_BOUNDARY.md`, was missing from
  all 6 translations even though the file was already listed in each
  one's own Directory Structure tree. Added the equivalent paragraph +
  link to all 6.
- **`tools/bump_version.py`'s own auto-generated CHANGELOG heading
  embedded a literal calendar date** (`date.today().isoformat()`) into
  this public file - every real entry here is otherwise dated only by
  its position, never a literal date. The same bug, copied from the same
  template, found and fixed in the same pass across all 5 sibling
  bridges (BRIDGE-CNC/LASER/OPENPNP/PRINTER3D/ROS2) plus HYDRA-UMC-SDK
  and HYDRA-UMC-OS. Removed before it could ever actually land one (no
  prior real build in this repo's own history shows the script running
  mechanically without a hand-written entry replacing the stub first).
  Repo-hygiene fix, no runtime code changed, no version bump.
- **`run_forever()`'s initial MQTT connect now retries with backoff**
  (`connect_with_retry()`, new) - this bridge's process used to die
  outright if it started before HYDRA-UMC-MQTT-BROKER was listening yet,
  a real race between two independent systemd units with no ordering
  guarantee across a reboot. Only `OSError` (what an unreachable broker
  actually raises) is retried; anything else surfaces immediately as a
  real bug. Once connected, paho-mqtt's own `loop_forever()` already
  handles a later mid-session drop on its own - only the first connect
  needed this.

## [0.1.0] - Real MQTT transport over the real broker

- **`mqtt_transport.py`** (new) - reaches this bridge's already-real logic
  (`MoonrakerJobControl.start_job`/`pause_job`/`resume_job`/`cancel_job`,
  `PrinterBridge.plan`) over `HYDRA-UMC-MQTT-BROKER`, per the ecosystem's
  own "MQTT via the real broker, real commands included" decision -
  `hydra/bridges/printer3d/cmd/{status,job,start,pause,resume,cancel}` in,
  `hydra/bridges/printer3d/state` (retained) and `.../cmd/<verb>/result`
  out. `PrinterMqttBridge.handle_message()` is a pure(ish) topic
  dispatcher over a Moonraker base URL - fully testable against the same
  local `ThreadingHTTPServer` Moonraker fixture `test_moonraker.py`
  already uses, no real broker required. Adds no new physical authority:
  every command sent is one `moonraker.py` already implemented, and the
  same boundary (never streams raw G-code, never touches firmware/
  heaters/motion directly) applies unchanged. `run_forever()` is the thin
  real-I/O glue, lazily importing the new optional `paho-mqtt` dependency.
  16 new tests.

## [0.0.9] - Real, SDK-gated job commands (pre-real: connected, not simulated)

- **`moonraker.py`** - added `MoonrakerJobControl`, this bridge's first real
  write capability: `start_job()`/`pause_job()`/`resume_job()`/`cancel_job()`
  send real `POST` requests to Moonraker's own documented REST API
  (`/printer/print/start|pause|resume|cancel`,
  [moonraker.readthedocs.io/en/latest/external_api/printer](https://moonraker.readthedocs.io/en/latest/external_api/printer/)).
  This is a deliberate, explicit expansion of this bridge's own boundary (see
  the updated manifest `notes`) - but it never bypasses this ecosystem's
  safety gate: `start_job()` routes through the exact same `evaluate_job()`
  decision every productive dispatch in this ecosystem uses (`PrinterBridge.
  plan()`) before a single byte reaches Moonraker; `pause_job()`/`cancel_job()`
  are always allowed, matching the same de-escalation reasoning already
  applied to `ABORT`/`HOLD_POSITION` elsewhere; `resume_job()` uses a
  standalone gate requiring a genuinely `HOLDING` printer (not the generic
  IDLE-based gate, which is backwards for resuming a paused job - same
  reasoning already applied to DROIDS's `stand_request()`/`sit_request()`).
  `start_job()` also rejects a path-traversal or empty filename before any
  network call. This still never streams raw G-code, touches firmware, or
  claims heater/motion authority - Moonraker/Klipper keep that, unchanged.
- 9 new regression tests against the same real fixture HTTP server pattern,
  now also serving real `POST` responses - 35/35 tests passing.

## [0.0.8] - Real print_stats confirmation, not just klippy_state

- Bound the read-only Moonraker readiness response to 64 KiB before JSON
  decoding. Oversized responses now fail closed as `OFFLINE` instead of
  consuming an unbounded response body.
- **`moonraker.py`** - `MoonrakerProbe` now also queries Moonraker's real,
  separate `print_stats` object
  (`/printer/objects/query?print_stats=state`, researched against
  [moonraker.readthedocs.io/en/latest/printer_objects](https://moonraker.readthedocs.io/en/latest/printer_objects/))
  before trusting a bare `klippy_state=ready` reading as `IDLE`. Klipper's
  own `klippy_state` stays `"ready"` throughout an entire print - it never
  distinguished "firmware connected" from "actively mid-print", a real gap
  that could let a new productive job be evaluated as safe to dispatch
  onto a printer that is genuinely busy. `print_stats.state` is a real,
  closed set (`standby`/`printing`/`paused`/`complete`/`error`/
  `cancelled`): `printing` now maps to `RUNNING`, `paused` to `HOLDING`,
  `error` to `FAULT`; `standby`/`complete`/`cancelled` defer to the
  original `klippy_state` reading. A failure to confirm `print_stats`
  itself fails closed to `OFFLINE`, matching this probe's own established
  reasoning that an unconfirmed printer is not safer to trust than one
  reporting an unknown state.
- 9 new/updated regression tests against a real path-aware fixture HTTP
  server - 25/25 tests passing.

## [0.0.7]

- Added `docs/BRIDGE_GUIDE.md`, complementing the slicer and profile-boundary
  documents with software compatibility, scripts and hardware acceptance flow.
- Removed the duplicated terminal BUILD & RUN section from all seven README files.
- Added an offline CLI that compares one local artifact with one local profile
  JSON and preserves `execution_authorized: false` in its output.
- Added CLI contract coverage; the full suite now has seventeen tests.
- Synchronized package metadata, ecosystem manifest and all seven README files.

## [0.0.6]

- Added `PrintProfile` and `assess_artifact_profile()` for declared local
  artifact/profile compatibility evidence.
- Made the non-escalation rule executable: every assessment returns
  `execution_authorized: false`, including a compatible profile match.
- Added three deterministic tests for compatible, incompatible and invalid
  profile evidence; the full suite now has sixteen tests.
- Synchronized package metadata, ecosystem manifest and all seven README files.

## [0.0.5]

- Added a safe, local artifact-inspection lane for ordinary FDM G-code from
  OrcaSlicer, Ultimaker Cura, PrusaSlicer, Bambu Studio and other slicers.
- Added read-only recognition and SHA-256 evidence for `.gcode.3mf`, generic
  `.3mf`, and opaque resin-slice formats used by Lychee-compatible workflows.
- Explicitly kept all slicer and printer control out of scope: no application
  launch, profile change, package extraction, G-code parsing/execution, upload
  or print start is performed.
- Added six deterministic artifact tests and compile validation for `tools/`;
  the full local suite now has thirteen tests.
- Synchronized package metadata, ecosystem manifest and all seven README files.

## [0.0.4]

- Synchronized the English README and all six translated README files with the
  released readiness-probe scope, current version and seven-test coverage.
- Successful incremental build: synchronized package metadata and
  `hydra-umc.project.json`.

## [0.0.3]

- Normalized surrounding whitespace in a configured Moonraker base URL before
  opening the documented readiness request.
- Made a non-string endpoint value fail safe as `OFFLINE` instead of allowing
  a configuration-type error to escape the probe.
- Successful incremental build: synchronized package metadata and
  `hydra-umc.project.json`.

## [0.0.2]

- Added a deterministic local HTTP integration test for Moonraker's read-only
  `GET /printer/info` readiness endpoint; it verifies the endpoint path and
  the `ready` state mapping without contacting a printer.
- Rejected non-HTTP(S) controller URLs before any request is opened, keeping a
  malformed or accidental local-file endpoint fail-safe as `OFFLINE`.
- Successful incremental build: synchronized package metadata and
  `hydra-umc.project.json`.

## [0.0.1]

- Added Moonraker readiness parser, SDK safety gate and local tests.
- Added non-mutating build-test scripts and CI SDK checkout.
- Standardized README (all 7 languages) and project banner to match the
  rest of the ecosystem's established-project structure.
- Fixed a real gap: `MoonrakerProbe.fetch()`'s own `parse_info()` already
  failed safe (`OFFLINE`) for a malformed or unexpected response shape,
  but the network call around it had no equivalent handling - Moonraker
  being unreachable, a DNS/timeout error, or a non-JSON response raised
  an unhandled exception instead of that same safe fallback. Now wrapped
  and mapped to the same `OFFLINE` state - verified with a new test
  against a real closed port (no mocking).
- Promoted to `established`: manifest, docs, build-test/CI and this
  project's own real functional gap (above) all verified locally.
