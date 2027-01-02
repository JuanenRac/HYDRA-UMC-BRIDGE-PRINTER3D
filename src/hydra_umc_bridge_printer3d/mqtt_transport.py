# =============================================================================
# HYDRA-UMC-BRIDGE-PRINTER3D - Real MQTT transport over HYDRA-UMC-MQTT-BROKER
# Copyright (C) 2026 JuanenRac (Electro Hobby 3D) <electrohobby3d@gmail.com>
# GPL-3.0-or-later - see LICENSE
# =============================================================================
"""Reach this bridge's already-real logic over the real MQTT broker.

Every command this module can send is one `moonraker.py` already
implements (`MoonrakerJobControl.start_job`/`pause_job`/`resume_job`/
`cancel_job`/`emergency_stop`, `PrinterBridge.plan`) - this module adds a new
transport (MQTT, per the ecosystem's own "MQTT via the real broker, real
commands included" decision), it does not grant any new physical authority. It
never streams raw G-code and never touches firmware, heaters or motion
directly - the same real boundary `moonraker.py` already documents
applies unchanged: this only ever asks Moonraker's own already-safe REST
API to start/pause/resume/cancel an already-sliced, already-verified
gcode file already sitting on the printer's own filesystem (or, for the hard
stop, to halt the machine).

`PrinterMqttBridge.handle_message()` is the one real place topic routing
happens, and it is a pure(ish) dispatcher over a Moonraker `base_url` and
a `cell_state` callable - fully testable against the same kind of local
`ThreadingHTTPServer` fixture `test_moonraker.py` already uses, no real
MQTT broker required. `run_forever()` is the thin real-I/O glue that
lazily imports `paho-mqtt`.

Topic scheme (see HYDRA-UMC-MQTT-BROKER's own `hydra/bridges/<name>/...`
convention, `docs/BRIDGE_TOPICS.md`):
  hydra/bridges/printer3d/state             <- published, RETAINED (PrinterStatus + observed_at, epoch milliseconds)
  hydra/bridges/printer3d/cmd/status        -> (empty) re-fetch Moonraker readiness + publish state
  hydra/bridges/printer3d/cmd/job           -> BridgeJob JSON (job_to_dict shape) - the shared bridge-contract gate (plan only: it never acts)
  hydra/bridges/printer3d/cmd/start         -> {"job": <job_to_dict>, "filename": "part.gcode"}
  hydra/bridges/printer3d/cmd/pause         -> (empty) always allowed
  hydra/bridges/printer3d/cmd/resume        -> (empty) requires a genuinely HOLDING printer
  hydra/bridges/printer3d/cmd/cancel        -> (empty) always allowed
  hydra/bridges/printer3d/cmd/emergency_stop -> (empty) always allowed, the hard stop (Klipper M112)
  hydra/bridges/printer3d/cmd/stop          -> (empty) the common stop: cancels the print (HYDRA_UMC_PRINTER3D_STOP_ACTION=emergency_stop makes it M112)
  hydra/bridges/printer3d/availability      <- "online" / "offline", RETAINED (the broker publishes "offline" if this bridge dies)
  hydra/bridges/printer3d/cmd/<verb>/result <- published, one JSON result per command above

Stop commands (pause, cancel, emergency_stop) are handled on a lane of their own, so a slow Moonraker answering a
start or a status request never delays them. A payload larger than 16 KiB, a payload that cannot be read and any
unexpected failure while handling a message are answered with a refusal on the result topic; they never end the loop.
"""

from __future__ import annotations

import dataclasses
import json
import logging
import os
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict
from typing import Any, Callable

from hydra_umc_sdk.bridge_contract import BridgeError, CellState, JobPhase, MachineState, decision_to_dict, job_from_dict
from hydra_umc_sdk.command_correlation import answer_with_request_id, parse_start_metadata, read_request_id, start_matches
from hydra_umc_sdk.job_intake import IdempotencyStore
from hydra_umc_sdk.signed_commands import CommandVerifier
from hydra_umc_sdk.bridge_transport import BridgeHardening, hardening_from_environment
from hydra_umc_sdk.bridge_transport import MessageDispatcher as SharedMessageDispatcher
from hydra_umc_sdk.bridge_transport import MqttPublish, connect_with_retry, open_bridge_client  # noqa: F401

from hydra_umc_sdk.global_stop import GlobalStopGuard, GlobalStopSettings, follow_on_connect, settings_from_environment
from .execution import with_execution
from .command_log import CommandStats, key_of, outcome_of
from .heartbeat import StateHeartbeat, interval_from_environment
from .moonraker import MoonrakerJobControl, MoonrakerProbe, PrinterBridge, PrinterStatus, api_key_from_env, validate_gcode_filename

TOPIC_PREFIX = "hydra/bridges/printer3d/"
AVAILABILITY_TOPIC = f"{TOPIC_PREFIX}availability"
IN_DOUBT_CONSULT_ENVIRONMENT = "HYDRA_UMC_PRINTER3D_IN_DOUBT_CONSULT"
COMMAND_CORRELATION_ENVIRONMENT = "HYDRA_UMC_PRINTER3D_COMMAND_CORRELATION"

# A command is a few hundred bytes; anything larger is not a command, and parsing it is how a hostile payload costs the bridge its memory or its stack.
MAX_PAYLOAD_BYTES = 16 * 1024

# Handled on their own lane: a stop must never wait behind a slow start or status request.
STOP_VERBS = frozenset({"cmd/pause", "cmd/cancel", "cmd/emergency_stop", "cmd/stop"})
STOP_ACTION_ENVIRONMENT = "HYDRA_UMC_PRINTER3D_STOP_ACTION"

# Refused while the server announces a global stop (when the bridge follows it): a resume and a start move the printer, a job asks for work (an abort is let through).
MOVING_VERBS: frozenset[str] = frozenset({"cmd/resume", "cmd/start"})
GLOBAL_STOP_ENVIRONMENT_NAME = "PRINTER3D"

# Obeying the global stop is the factory setting: a host switches it off with one of these words in HYDRA_UMC_PRINTER3D_GLOBAL_STOP.
GLOBAL_STOP_OFF_WORDS = frozenset({"0", "false", "no", "off"})


def global_stop_settings_from_environment() -> GlobalStopSettings:
    """The `HYDRA_UMC_PRINTER3D_GLOBAL_STOP*` switches of the host, with the stop obeyed unless the first one says 0, false, no or off."""
    value = os.environ.get(f"HYDRA_UMC_{GLOBAL_STOP_ENVIRONMENT_NAME}_GLOBAL_STOP", "").strip().lower()
    return dataclasses.replace(settings_from_environment(GLOBAL_STOP_ENVIRONMENT_NAME), enabled=value not in GLOBAL_STOP_OFF_WORDS)

# With the command correlation on, a request_id that is present but not valid refuses these commands. A stop is never among them: a stop does not wait for a well-formed id.
REQUEST_ID_CHECKED_VERBS: frozenset[str] = frozenset({"cmd/job", "cmd/start", "cmd/resume"})

# What the printer can say about a file: its sha256 and the profile it was prepared for; either may be unknown (None).
FileFacts = Callable[[str], "tuple[str | None, str | None]"]

_LOG = logging.getLogger(__name__)


def _status_payload(status: PrinterStatus, observed_at_ms: int) -> str:
    payload = asdict(status)
    payload["state"] = status.state.value
    # when this reading was taken: a retained state without it cannot be told from one that is hours old
    payload["observed_at"] = observed_at_ms
    return json.dumps(payload)


RESULT_QOS = 1  # an answer to a command is published at least once, like the other bridges; the retained state stays at 0


def _result_payload(topic: str, result: object) -> MqttPublish:
    payload = asdict(result)  # type: ignore[call-overload]
    return MqttPublish(topic, json.dumps(payload), qos=RESULT_QOS)


def _with_request_id(publishes: list[MqttPublish], request_id: str) -> list[MqttPublish]:
    """Repeats `request_id` in every result the bridge publishes for a command; the state topics are left alone."""
    out: list[MqttPublish] = []
    for publish in publishes:
        if publish.topic.endswith("/result"):
            try:
                body = json.loads(publish.payload)
            except ValueError:
                body = None
            if isinstance(body, dict):
                try:
                    publish = MqttPublish(publish.topic, json.dumps(answer_with_request_id(body, request_id)), publish.retain, publish.qos)
                except BridgeError:
                    pass  # the answer already carries another id: it is left as it is
        out.append(publish)
    return out


def _refusal(suffix: str, reason: str) -> list[MqttPublish]:
    """The answer to a command that could not be handled; nothing for a topic that is not a `cmd/<verb>`."""
    parts = suffix.split("/")
    if len(parts) != 2 or parts[0] != "cmd":
        return []
    result = {"allowed": False, "executed": False, "reason": reason, "http_status": None}
    return [MqttPublish(f"{TOPIC_PREFIX}{suffix}/result", json.dumps(result), qos=RESULT_QOS)]


class PrinterMqttBridge:
    """Real command/telemetry dispatch for this bridge's MQTT topics.

    `cell_state` is a callable, not a fixed value - the real cell
    coordination state can change between messages, and every gated
    command here must always act on the current reading.

    `api_key` is the Moonraker API key (sent as `X-Api-Key`); when it is not
    given the `MOONRAKER_API_KEY` environment variable is used, if set.
    """

    def __init__(
        self,
        base_url: str,
        cell_state: Callable[[], CellState],
        idempotency: IdempotencyStore | None = None,
        *,
        api_key: str | None = None,
        clock: Callable[[], float] = time.time,
        global_stop: GlobalStopGuard | GlobalStopSettings | None = None,
        publish_execution: bool = False,
        in_doubt_consult: bool | None = None,
        command_correlation: bool | None = None,
        file_facts: FileFacts | None = None,
        follow_redirects: bool = False,
        require_bed_clear: bool = True,
    ) -> None:
        """`in_doubt_consult` makes a repeated job or start key whose first attempt left no answer be answered with what the printer reports now instead of a plain refusal
        (default: `HYDRA_UMC_PRINTER3D_IN_DOUBT_CONSULT=1`, else off); nothing is ever run again for it.
        `command_correlation` (default: `HYDRA_UMC_PRINTER3D_COMMAND_CORRELATION=1`, else off) repeats the `request_id` of a command in its answers and checks the `sha256` and `profile_id` a
        `cmd/start` names against `file_facts(filename)`; a value the command names and the printer cannot confirm refuses the start. Without the switch both fields are ignored as before.
        `follow_redirects` (off by default) off makes a redirect from Moonraker a refusal with its reason instead of a request that was sent on to another address."""
        # docs/BRIDGE_CONTRACT.md: the idempotency key of a job is handled once; a repeat gets the answer that was given, so a repeated start never starts a second print
        self._idempotency = idempotency
        # off unless HYDRA_UMC_PRINTER3D_SIGNED_COMMANDS=yes; then an unusable key stops the start
        self._verifier = CommandVerifier.from_environment("PRINTER3D")
        # follows the global stop that the server announces (global_stop.py); on unless HYDRA_UMC_PRINTER3D_GLOBAL_STOP says 0, false, no or off, or a guard is given
        if isinstance(global_stop, GlobalStopGuard):
            self.global_stop = global_stop
        elif global_stop is not None:
            self.global_stop = GlobalStopGuard(global_stop)
        else:
            self.global_stop = GlobalStopGuard(global_stop_settings_from_environment())
        if not self.global_stop.enabled:
            _LOG.warning(
                "the global stop is switched off in the local configuration ([global_stop] enabled = false in the configuration file, or HYDRA_UMC_PRINTER3D_GLOBAL_STOP): "
                "this bridge will NOT obey a global stop. The setting is left as it is; switch it on again to obey the stop"
            )
        # execution.py: after every `state` message, the MTConnect execution value that goes with it (off unless asked for)
        self._publish_execution = publish_execution
        # [gate] require_bed_clear: a start must say that the bed is empty (on unless switched off)
        self._require_bed_clear = require_bed_clear
        self._in_doubt_consult = in_doubt_consult if in_doubt_consult is not None else os.environ.get(IN_DOUBT_CONSULT_ENVIRONMENT, "").strip() == "1"
        self._correlation = command_correlation if command_correlation is not None else os.environ.get(COMMAND_CORRELATION_ENVIRONMENT, "").strip() == "1"
        self._file_facts = file_facts
        self._base_url = base_url
        self._cell_state = cell_state
        self._clock = clock
        # command_log.py: one log line per command and counters, read with cmd/metrics
        self.stats = CommandStats(clock)
        key = api_key if api_key is not None else api_key_from_env()
        self._probe = MoonrakerProbe(key, follow_redirects=follow_redirects)
        self._control = MoonrakerJobControl(key, follow_redirects=follow_redirects)
        self._gate = PrinterBridge()

    def refresh_status(self) -> PrinterStatus:
        """Fetch real Moonraker readiness right now - never cached.

        The reading is not remembered for `start`/`resume`/`cmd/job` to
        reuse: kept with no expiry, a printer that started printing (or
        finished a pause) seconds after the last `cmd/status` fetch would
        still gate against the stale reading. Every command that needs
        readiness calls this immediately before deciding, exactly like
        CNC/LASER's own per-command refresh."""

        return self._probe.fetch(self._base_url)

    def handle_message(self, topic: str, payload: bytes, *, retained: bool = False) -> list[MqttPublish]:
        """Route one real inbound MQTT message. An unrecognised `cmd/`
        sub-topic (this bridge subscribes to `cmd/#`, a wildcard) is
        silently ignored, never an error - a future sibling topic this
        version does not know about yet must never crash the message loop.

        `retained` is True when the broker delivered this message
        because of the MQTT retain flag, not because a client just
        published it live. `on_connect()`'s own `subscribe("cmd/#")`
        replays every currently-retained message on that wildcard the
        instant it (re)subscribes - which happens on every reconnect, not
        just once at startup - so a retained `cmd/start`/`cmd/resume`
        would otherwise re-start or re-resume a real print job with no
        new operator intent behind it, every single time this bridge
        reconnects. A retained delivery is always ignored here (a retained
        `cmd/status` too: it answers only a live request), before it ever
        reaches a real command.

        This never raises: an oversized payload and any failure while handling
        the message come back as a refusal on the verb's result topic.
        """

        if retained:
            return []
        if not topic.startswith(TOPIC_PREFIX):
            return []
        suffix = topic[len(TOPIC_PREFIX) :]
        started = time.monotonic()
        if len(payload) > MAX_PAYLOAD_BYTES:
            out = _refusal(suffix, f"payload is larger than {MAX_PAYLOAD_BYTES} bytes")
            self._count(suffix, out, started, None)
            return out
        refused = self.global_stop.refusal(suffix, payload, moving=MOVING_VERBS)
        if refused is not None:
            out = _refusal(suffix, refused)
            self._count(suffix, out, started, key_of(payload))
            return out
        request_id = None
        if self._correlation:
            request_id, invalid = self._request_id_of(suffix, payload)
            if invalid is not None:
                out = _refusal(suffix, invalid)
                self._count(suffix, out, started, key_of(payload))
                return out
        try:
            out = self._dispatch(suffix, payload)
            if request_id is not None:
                out = _with_request_id(out, request_id)
            self._count(suffix, out, started, key_of(payload))
            return with_execution(out) if self._publish_execution else out
        except Exception as error:  # noqa: BLE001 - nothing a message does may end the loop
            _LOG.exception("could not handle %s", topic)
            out = _refusal(suffix, f"the command could not be handled: {type(error).__name__}")
            if suffix.startswith("cmd/"):
                self.stats.record(suffix, "error", (time.monotonic() - started) * 1000.0, key_of(payload))
            return out

    @staticmethod
    def _request_id_of(suffix: str, payload: bytes) -> tuple[str | None, str | None]:
        """The request_id of a command and, when it is present but not valid and the verb is one that is checked, the reason to refuse it."""
        if not payload or not payload.lstrip().startswith(b"{"):
            return None, None
        try:
            body = json.loads(payload)
        except (ValueError, UnicodeDecodeError):
            return None, None
        if not isinstance(body, dict):
            return None, None
        try:
            return read_request_id(body), None
        except BridgeError as error:
            return None, (str(error) if suffix in REQUEST_ID_CHECKED_VERBS else None)

    def _count(self, suffix: str, out: list[MqttPublish], started: float, key: str | None) -> None:
        """Count a command that ended; `cmd/metrics` itself is not counted, and a topic that is not a command is not either."""
        if not suffix.startswith("cmd/") or suffix == "cmd/metrics":
            return
        self.stats.record(suffix, outcome_of([str(item.payload) for item in out if item.topic.endswith("/result")]), (time.monotonic() - started) * 1000.0, key)

    def _dispatch(self, suffix: str, payload: bytes) -> list[MqttPublish]:
        if suffix == "cmd/metrics":
            return [MqttPublish(f"{TOPIC_PREFIX}metrics", json.dumps(self.stats.snapshot(), sort_keys=True))]
        if suffix == "cmd/status":
            return [MqttPublish(f"{TOPIC_PREFIX}state", _status_payload(self.refresh_status(), int(self._clock() * 1000)), retain=True)]
        if suffix == "cmd/stop":
            # the name every bridge answers to (the server sends it)
            hard = os.environ.get(STOP_ACTION_ENVIRONMENT, "").strip() == "emergency_stop"
            result = self._control.emergency_stop(self._base_url) if hard else self._control.cancel_job(self._base_url)
            return [_result_payload(f"{TOPIC_PREFIX}cmd/stop/result", result)]
        if suffix == "cmd/pause":
            return [_result_payload(f"{TOPIC_PREFIX}cmd/pause/result", self._control.pause_job(self._base_url))]
        if suffix == "cmd/cancel":
            return [_result_payload(f"{TOPIC_PREFIX}cmd/cancel/result", self._control.cancel_job(self._base_url))]
        if suffix == "cmd/emergency_stop":
            return [_result_payload(f"{TOPIC_PREFIX}cmd/emergency_stop/result", self._control.emergency_stop(self._base_url))]
        if suffix == "cmd/resume":
            status = self.refresh_status()
            result = self._control.resume_job(self._cell_state(), status, self._base_url)
            return [_result_payload(f"{TOPIC_PREFIX}cmd/resume/result", result)]
        if suffix == "cmd/start":
            return [self._handle_start(payload)]
        if suffix == "cmd/job":
            return [self._handle_job(payload)]
        return []

    def _handle_start(self, payload: bytes) -> MqttPublish:
        result_topic = f"{TOPIC_PREFIX}cmd/start/result"
        try:
            request = json.loads(payload)
            if not isinstance(request, dict):
                raise ValueError("start payload must be a JSON object")
            job = job_from_dict(request["job"])
            filename = request["filename"]
            metadata = parse_start_metadata(request) if self._correlation else None
        except (json.JSONDecodeError, BridgeError, KeyError, ValueError, UnicodeDecodeError) as error:
            result: Any = {"allowed": False, "executed": False, "reason": f"malformed start payload: {error}", "http_status": None}
            return MqttPublish(result_topic, json.dumps(result), qos=RESULT_QOS)
        if self._require_bed_clear and request.get("bed_clear") is not True:
            held = {"allowed": False, "executed": False, "reason": "the configuration asks for a confirmation that the bed is empty: send \"bed_clear\": true with the start", "http_status": None}
            return MqttPublish(result_topic, json.dumps(held), qos=RESULT_QOS)
        problem = validate_gcode_filename(filename)
        if problem:
            # before the name is used against Moonraker at all
            invalid = {"allowed": False, "executed": False, "reason": problem, "http_status": None}
            return MqttPublish(result_topic, json.dumps(invalid), qos=RESULT_QOS)
        # one key space per verb: asking the gate with `cmd/job` and then starting with the same job must start it
        key = f"start:{job.idempotency_key}"
        repeat = self._repeat(key, result_topic, {"allowed": False, "executed": False, "reason": "this idempotency_key was already handled", "http_status": None})
        if repeat is not None:
            return repeat
        try:
            if metadata is not None and metadata.present:
                sha256, profile_id = self._file_facts(filename) if self._file_facts is not None else (None, None)
                matches, why = start_matches(metadata, file_sha256=sha256, profile_id=profile_id)
                if not matches:
                    refused: Any = {"allowed": False, "executed": False, "reason": why, "http_status": None}
                    return self._answer(key, MqttPublish(result_topic, json.dumps(refused), qos=RESULT_QOS))
            status = self.refresh_status()
            result = self._control.start_job(job, self._cell_state(), status, self._base_url, filename)
            return self._answer(key, _result_payload(result_topic, result))
        except Exception as error:  # noqa: BLE001
            _LOG.exception("cmd/start failed")
            failure = {"allowed": False, "executed": False, "reason": f"the start could not be handled: {type(error).__name__}", "http_status": None}
            return self._answer(key, MqttPublish(result_topic, json.dumps(failure), qos=RESULT_QOS))

    def _handle_job(self, payload: bytes) -> MqttPublish:
        result_topic = f"{TOPIC_PREFIX}cmd/job/result"
        topic = f"{TOPIC_PREFIX}cmd/job"
        if self._verifier.enabled:
            try:
                signed = json.loads(payload)
            except (ValueError, RecursionError):
                signed = None
            verdict = self._verifier.check(topic, signed)
            if not verdict.ok:
                return MqttPublish(result_topic, json.dumps({"allowed": False, "reason": verdict.reason}), qos=RESULT_QOS)
        try:
            job = job_from_dict(json.loads(payload))
        except (json.JSONDecodeError, BridgeError, UnicodeDecodeError) as error:
            decision: Any = {"allowed": False, "reason": f"malformed job payload: {error}"}
            return MqttPublish(result_topic, json.dumps(decision), qos=RESULT_QOS)
        if job.phase is JobPhase.ABORT:
            # an abort only asks a question here: its answer never depends on a key, a key store or the printer
            answered: Any = decision_to_dict(self._gate.plan(job, self._cell_state(), PrinterStatus(MachineState.OFFLINE, "not read")))
            answered["mode"] = "gate-only"
            answered["forwarded"] = False
            answered["reason"] = "abort acknowledged by the gate only - nothing was stopped; publish cmd/cancel or cmd/emergency_stop to stop the printer"
            return MqttPublish(result_topic, json.dumps(answered), qos=RESULT_QOS)
        key = f"job:{job.idempotency_key}"
        repeat = self._repeat(key, result_topic, {"allowed": False, "reason": "this idempotency_key was already handled"})
        if repeat is not None:
            return repeat
        try:
            status = self.refresh_status()
            decision = self._gate.plan(job, self._cell_state(), status)
            result = decision_to_dict(decision)
            result["mode"] = "gate-only"
            return self._answer(key, MqttPublish(result_topic, json.dumps(result), qos=RESULT_QOS))
        except Exception as error:  # noqa: BLE001
            _LOG.exception("cmd/job failed")
            failure = {"allowed": False, "reason": f"the job could not be handled: {type(error).__name__}"}
            return self._answer(key, MqttPublish(result_topic, json.dumps(failure), qos=RESULT_QOS))

    def _repeat(self, key: str, result_topic: str, fallback: dict) -> MqttPublish | None:
        """None when this job key is new (it is claimed now); otherwise the answer given the first time, which is sent again instead of running the job a second time."""
        if self._idempotency is None or self._idempotency.claim(key):
            return None
        stored = self._idempotency.recall(key)
        if stored is None and self._in_doubt_consult:
            stored = self._report_for_key_in_doubt(key, fallback)
        return MqttPublish(result_topic, stored if stored is not None else json.dumps(fallback), qos=RESULT_QOS)

    def _report_for_key_in_doubt(self, key: str, fallback: dict) -> str | None:
        """What Moonraker says now about a job or start whose first attempt left no answer; the answer is stored under the key, so a further repeat gets the same one.

        It is a reading, not a decision: nothing is evaluated or started. A printer that cannot be read gives None and the repeat is refused.
        """
        try:
            status = self.refresh_status()
        except Exception:  # noqa: BLE001 - a failing query leaves the repeat refused, it does not stop the bridge
            return None
        if status.state is MachineState.OFFLINE:
            return None
        report = dict(fallback)
        report.update(
            {
                "allowed": False,
                "in_doubt": True,
                "reason": f"the first attempt of this key left no answer; the printer now reports {status.state.value} and nothing is run again",
                "machine_state": status.state.value,
                "printer_message": status.message,
            }
        )
        answer = json.dumps(report)
        if self._idempotency is not None:
            self._idempotency.remember(key, answer)
        return answer

    def _answer(self, key: str, publish: MqttPublish) -> MqttPublish:
        if self._idempotency is not None:
            self._idempotency.remember(key, publish.payload)
        return publish


class MessageDispatcher(SharedMessageDispatcher):
    """Takes the messages off the network thread: a slow Moonraker must not hold up the MQTT keep-alive, and a stop must not wait behind anything.

    Ordinary commands run one at a time, in order, on one lane; the stop commands (`STOP_VERBS`) run on a second lane.
    The emergency stop shares neither: Moonraker answers a pause only when its macro has ended, and M112 must not wait for that.
    """

    def __init__(self, bridge: object, stop_verbs: frozenset[str] = STOP_VERBS, **limits: int) -> None:
        super().__init__(bridge, TOPIC_PREFIX, stop_verbs, **limits)  # type: ignore[arg-type]
        guard = getattr(bridge, "global_stop", None)
        self._global_stop = guard if isinstance(guard, GlobalStopGuard) else None
        # several workers: a repeated emergency stop does not wait for the answer to the one before it
        self._emergency_lane = ThreadPoolExecutor(max_workers=4, thread_name_prefix="hydra-bridge-emergency")

    def on_message(self, client: object, userdata: object, message: object) -> None:
        # the announcement of the global stop is retained: it is the state, not a replay, so it is read before the retained check of the shared dispatcher
        guard = self._global_stop
        if guard is not None and guard.enabled and getattr(message, "topic", None) == guard.topic:
            guard.observe(bytes(message.payload))  # type: ignore[attr-defined]
            return
        topic = getattr(message, "topic", None)
        hard_stop = os.environ.get(STOP_ACTION_ENVIRONMENT, "").strip() == "emergency_stop"
        if topic == f"{TOPIC_PREFIX}cmd/emergency_stop" or (hard_stop and topic == f"{TOPIC_PREFIX}cmd/stop"):
            if not getattr(message, "retain", False):  # a replay by the broker, never a request
                self._emergency_lane.submit(self._handle, client, topic, bytes(message.payload))  # type: ignore[attr-defined]
            return
        super().on_message(client, userdata, message)

    def close(self, wait: bool = True) -> None:
        super().close(wait)
        self._emergency_lane.shutdown(wait)


def run_forever(
    bridge: PrinterMqttBridge,
    host: str,
    port: int = 1883,
    client_id: str = "hydra-umc-bridge-printer3d",
    *,
    max_connect_attempts: int = 5,
    connect_retry_delay_seconds: float = 2.0,
    username: str | None = None,
    password: str | None = None,
    hardening: BridgeHardening | None = None,
    heartbeat_interval_s: float | None = None,
    subscriber_factory: "Callable[[Callable[[MqttPublish], object]], Any] | None" = None,
) -> None:
    """Connect to a real HYDRA-UMC-MQTT-BROKER and dispatch forever.

    The only place this module imports paho-mqtt - lazily, so the rest of
    this module (and every test) works on a host without it installed.

    `username`/`password` are optional (matching
    HYDRA-UMC-MQTT-BROKER's own `MQTT_AUTH_JSON` authentication, which is
    itself opt-in) - a broker deployed with authentication required had no
    way to be reached from here at all before this. `password` is only
    meaningful together with `username`; a caller supplying `password`
    alone almost certainly meant to set both, so that combination is
    rejected rather than silently connecting unauthenticated.

    The bridge announces itself on `availability`: "online" once connected, and
    the broker publishes "offline" (the Last Will) if the connection is lost.

    `heartbeat_interval_s` (default: `HYDRA_UMC_PRINTER3D_HEARTBEAT_S`, off when unset) publishes the state every that many seconds; see heartbeat.py.

    `subscriber_factory` (the websocket of the service, off unless its table says so) receives the function that publishes a message and returns the
    subscriber to run (see moonraker_ws.py); while that subscriber is not healthy the polling of the heartbeat is what keeps the state fresh.
    """

    if password is not None and username is None:
        raise ValueError("password was given without a username - MQTT credentials need both")

    # the limits of the transport are off unless the settings (the file of the service, else its environment) switch them on: see hydra_umc_sdk.bridge_transport.BridgeHardening
    hardening = hardening if hardening is not None else hardening_from_environment(GLOBAL_STOP_ENVIRONMENT_NAME)
    dispatcher = MessageDispatcher(bridge, **hardening.dispatcher_kwargs())  # type: ignore[arg-type]  # the keywords are ints; the stop verbs stay the default
    guard = getattr(bridge, "global_stop", None)  # a bridge object that is not one of ours has none: nothing to follow
    interval = heartbeat_interval_s if heartbeat_interval_s is not None else interval_from_environment()
    heartbeat: StateHeartbeat | None = None
    subscriber: Any = None
    try:
        client = open_bridge_client(
            host,
            port,
            client_id=client_id,
            topic_prefix=TOPIC_PREFIX,
            dispatcher=dispatcher,
            username=username,
            password=password,
            max_connect_attempts=max_connect_attempts,
            connect_retry_delay_seconds=connect_retry_delay_seconds,
            on_connected=follow_on_connect(guard) if isinstance(guard, GlobalStopGuard) else None,
            **hardening.connect_kwargs(),
        )
        def send(publish: Any) -> object:
            return client.publish(publish.topic, publish.payload, qos=getattr(publish, "qos", 0), retain=publish.retain)  # type: ignore[attr-defined]

        if subscriber_factory is not None:
            subscriber = subscriber_factory(send)
            subscriber.start()
        if interval > 0.0:
            heartbeat = StateHeartbeat(
                # the websocket already keeps the state fresh while it is healthy; the polling takes over when it is not
                lambda: [] if subscriber is not None and subscriber.healthy else bridge.handle_message(f"{TOPIC_PREFIX}cmd/status", b""),
                send,
                interval,
            )
            heartbeat.start()
        client.loop_forever()  # type: ignore[attr-defined]
    finally:
        if subscriber is not None:
            subscriber.stop()
        if heartbeat is not None:
            heartbeat.stop()
        dispatcher.close(wait=False)
