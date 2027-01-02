# =============================================================================
# HYDRA-UMC-BRIDGE-PRINTER3D - silent printers, endless ages and start guards
# Copyright (C) 2026 JuanenRac (Electro Hobby 3D) <electrohobby3d@gmail.com>
# GPL-3.0-or-later - see LICENSE
# =============================================================================
"""Regression tests: a websocket that goes silent, ages that never run out, an unanswered command, the ABORT answer, the file name and the empty bed."""

from __future__ import annotations

import json
import sqlite3
import tomllib
import unittest
from pathlib import Path
from unittest import mock

from hydra_umc_sdk.bridge_contract import BridgeJob, CellState, JobPhase, MachineState, job_to_dict
from hydra_umc_sdk.job_intake import IdempotencyStore

from hydra_umc_bridge_printer3d import moonraker, mqtt_transport, service
from hydra_umc_bridge_printer3d.moonraker_ws import MoonrakerSubscriber, WebSocketSettings

EXAMPLE = Path(__file__).resolve().parents[1] / "docs" / "deploy" / "bridge-printer3d.example.toml"


def example() -> dict:
    return tomllib.loads(EXAMPLE.read_text(encoding="utf-8"))


def bridge(**keywords):
    return mqtt_transport.PrinterMqttBridge("http://printer.invalid", lambda: CellState.READY, **keywords)


def job(phase=JobPhase.PROCESS):
    return job_to_dict(BridgeJob("j1", "k1", "cell", phase, MachineState.IDLE, {}))


def send(target, verb, body):
    return json.loads(target.handle_message(f"{mqtt_transport.TOPIC_PREFIX}{verb}", json.dumps(body).encode())[0].payload)


class Silent:
    """A socket that stays open and never says anything; the clock moves ten seconds with every read."""

    def __init__(self):
        self.now = 0.0
        self.reads = 0

    def send(self, text):
        pass

    def recv(self):
        self.reads += 1
        self.now += 10.0
        if self.reads > 20:
            raise AssertionError("the silence was never noticed")
        return None

    def close(self):
        pass


class SilenceTests(unittest.TestCase):
    def test_a_silent_socket_is_a_lost_connection(self):
        socket = Silent()
        subscriber = MoonrakerSubscriber("ws://printer.invalid/websocket", lambda message: None, connect=lambda *a: socket, clock=lambda: socket.now)
        with self.assertLogs(level="WARNING") as logs:
            subscriber.run_once()
        self.assertIn("no message for 30 seconds", "".join(logs.output))
        self.assertFalse(subscriber.healthy)

    def test_the_limit_is_a_setting_and_must_be_finite(self):
        WebSocketSettings(silence_timeout_seconds=0).validate()
        for bad in (float("inf"), float("nan"), -1.0):
            with self.assertRaises(ValueError):
                WebSocketSettings(silence_timeout_seconds=bad).validate()


class ConfigTests(unittest.TestCase):
    def test_an_age_that_never_runs_out_is_refused(self):
        for bad in (float("inf"), float("nan")):
            data = example()
            data["cell_state"] = {"source": "file", "path": "/tmp/cell", "max_age_seconds": bad}
            with self.assertRaises(service.ConfigError):
                service.parse_config(data)

    def test_the_bed_clear_switch_is_on_from_the_factory_and_can_be_switched_off(self):
        self.assertTrue(service.parse_config(example()).require_bed_clear)
        data = example()
        data.pop("gate", None)
        self.assertTrue(service.parse_config(data).require_bed_clear)
        data["gate"] = {"require_bed_clear": False}
        self.assertFalse(service.parse_config(data).require_bed_clear)

    def test_a_bridge_built_with_nothing_asks_for_the_empty_bed(self):
        target = mqtt_transport.PrinterMqttBridge("http://printer.invalid", lambda: CellState.READY)
        answer = send(target, "cmd/start", {"job": job(), "filename": "part.gcode"})
        self.assertIn("bed_clear", answer["reason"])


class TimeoutTests(unittest.TestCase):
    def test_an_unanswered_command_may_have_been_carried_out(self):
        with mock.patch.object(moonraker, "_open", side_effect=TimeoutError("timed out")):
            result = moonraker.MoonrakerJobControl().pause_job("http://printer.invalid")
        self.assertIn("may have been carried out", result.reason)


class BrokenStore(IdempotencyStore):
    def claim(self, *arguments, **keywords):
        raise sqlite3.OperationalError("database is locked")


class AbortTests(unittest.TestCase):
    def test_an_abort_needs_neither_the_key_store_nor_the_printer(self):
        target = bridge(idempotency=BrokenStore(":memory:"))
        with mock.patch.object(target, "refresh_status", side_effect=AssertionError("the printer was asked")):
            answer = send(target, "cmd/job", job(JobPhase.ABORT))
        self.assertIn("nothing was stopped", answer["reason"])


class StartGuardTests(unittest.TestCase):
    def test_a_bad_file_name_never_reaches_moonraker(self):
        facts = mock.Mock(return_value=(None, None))
        target = bridge(command_correlation=True, file_facts=facts)
        answer = send(target, "cmd/start", {"job": job(), "filename": "../secrets", "sha256": "0" * 64})
        self.assertFalse(answer["allowed"])
        facts.assert_not_called()

    def test_a_start_needs_the_empty_bed_confirmed(self):
        target = bridge(require_bed_clear=True)
        answer = send(target, "cmd/start", {"job": job(), "filename": "part.gcode"})
        self.assertFalse(answer["allowed"])
        self.assertIn("bed_clear", answer["reason"])


if __name__ == "__main__":
    unittest.main()
