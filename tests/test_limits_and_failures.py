# =============================================================================
# HYDRA-UMC-BRIDGE-PRINTER3D - tests/test_limits_and_failures.py
# Copyright (C) 2026 JuanenRac (Electro Hobby 3D) <electrohobby3d@gmail.com>
# GPL-3.0-or-later - see LICENSE
# =============================================================================
"""Exact limits, non-numbers, wrong types and failures of the small pure helpers: the verdict of a command, the key of a job, the execution
messages, the heartbeat interval and the artifact inspection. Every case is deterministic and needs no network."""

import json
import tempfile
import unittest
from pathlib import Path

from hydra_umc_bridge_printer3d.artifacts import PrintArtifact, PrintArtifactKind, PrintTechnology, inspect_artifact
from hydra_umc_bridge_printer3d.command_log import MAX_KEY_CHARS, CommandStats, key_of, outcome_of
from hydra_umc_bridge_printer3d.execution import EXECUTION_TOPIC, STATE_TOPIC, execution_publish, execution_state, opcua_publish
from hydra_umc_bridge_printer3d.heartbeat import HEARTBEAT_ENVIRONMENT, MAX_INTERVAL_S, MIN_INTERVAL_S, interval_from_environment
from hydra_umc_bridge_printer3d.profiles import PrintProfile, assess_artifact_profile
from hydra_umc_sdk.bridge_transport import MqttPublish


class OutcomeVerdictTests(unittest.TestCase):
    def test_only_the_boolean_true_allows(self):
        for allowed in (1, "true", "True", [True], {"a": 1}, None, 0, ""):
            self.assertEqual(outcome_of([json.dumps({"allowed": allowed})]), "refused", repr(allowed))

    def test_only_the_boolean_false_is_a_failure_of_an_allowed_command(self):
        for executed in (None, 0, "", "false", []):
            self.assertEqual(outcome_of([json.dumps({"allowed": True, "executed": executed})]), "ok", repr(executed))
        self.assertEqual(outcome_of([json.dumps({"allowed": True})]), "ok")

    def test_an_answer_that_is_not_text_json_is_skipped(self):
        self.assertEqual(outcome_of([None, 7, b"\xff", "[1]", "null", '"allowed"', "NaN"]), "ok")
        self.assertEqual(outcome_of([None, json.dumps({"allowed": False})]), "refused")

    def test_the_first_verdict_wins_and_an_answer_without_one_is_skipped(self):
        refused, ok = json.dumps({"allowed": False}), json.dumps({"allowed": True, "executed": True})
        self.assertEqual(outcome_of([ok, refused]), "ok")
        self.assertEqual(outcome_of([json.dumps({"state": "IDLE"}), refused]), "refused")


class KeyOfLimitTests(unittest.TestCase):
    def test_the_cut_is_exactly_at_the_limit(self):
        for length, expected in ((MAX_KEY_CHARS - 1, MAX_KEY_CHARS - 1), (MAX_KEY_CHARS, MAX_KEY_CHARS), (MAX_KEY_CHARS + 1, MAX_KEY_CHARS)):
            body = json.dumps({"idempotency_key": "k" * length}).encode()
            self.assertEqual(len(key_of(body) or ""), expected, length)

    def test_an_empty_or_non_text_key_is_no_key(self):
        for key in ("", 0, 1, True, None, [], {}, 1.5):
            self.assertIsNone(key_of(json.dumps({"idempotency_key": key}).encode()), repr(key))
            self.assertIsNone(key_of(json.dumps({"job": {"idempotency_key": key}}).encode()), repr(key))

    def test_a_job_object_wins_over_the_top_level_key_even_without_its_own(self):
        self.assertIsNone(key_of(b'{"job": {}, "idempotency_key": "top"}'))
        self.assertEqual(key_of(b'{"job": {"idempotency_key": "in"}, "idempotency_key": "top"}'), "in")
        self.assertEqual(key_of(b'{"job": null, "idempotency_key": "top"}'), "top")

    def test_bytes_that_are_not_json_give_none(self):
        for payload in (b"\xff\xfe", b"NaN", b"null", b"true", b"7", b'"k"', b"{", None, 5):
            self.assertIsNone(key_of(payload), payload)


class StatsTests(unittest.TestCase):
    def test_the_start_time_is_cut_to_whole_seconds_without_rounding_up(self):
        self.assertEqual(CommandStats(clock=lambda: 0.999).snapshot()["since_s"], 0)
        self.assertEqual(CommandStats(clock=lambda: 1.0).snapshot()["since_s"], 1)

    def test_a_snapshot_before_any_command_is_empty(self):
        self.assertEqual(CommandStats(clock=lambda: 5.0).snapshot(), {"since_s": 5, "commands": {}})

    def test_the_duration_is_rounded_to_a_tenth_and_a_missing_key_is_null(self):
        stats = CommandStats(clock=lambda: 1.0)
        with self.assertLogs("hydra_umc_bridge_printer3d.commands", level="INFO") as logged:
            stats.record("cmd/pause", "ok", 1.249)
            stats.record("cmd/pause", "ok", 0.0, key="abc")
        first, second = (json.loads(record.getMessage()) for record in logged.records)
        self.assertEqual((first["duration_ms"], first["key"]), (1.2, None))
        self.assertEqual((second["duration_ms"], second["key"]), (0.0, "abc"))


class ExecutionMessageTests(unittest.TestCase):
    def state_message(self, body):
        return MqttPublish(STATE_TOPIC, json.dumps(body))

    def test_a_state_that_is_not_a_known_name_is_unavailable(self):
        for state in (None, True, 1, 1.5, [], {}, ["IDLE"], b"IDLE", "idle", " IDLE", "IDLE ", ""):
            self.assertEqual(execution_state(state), "UNAVAILABLE", repr(state))

    def test_a_state_message_without_a_state_still_gets_an_execution_that_says_unavailable(self):
        extra = execution_publish(self.state_message({"observed_at": 3}))
        self.assertEqual(extra.topic, EXECUTION_TOPIC)
        self.assertEqual(json.loads(extra.payload), {"execution": "UNAVAILABLE", "state": None, "observed_at": 3})

    def test_a_state_message_that_is_not_an_object_has_no_execution(self):
        for payload in ("null", "true", "7", '"IDLE"', "[]", "{", "NaN", ""):
            self.assertIsNone(execution_publish(MqttPublish(STATE_TOPIC, payload)), payload)

    def test_only_the_state_topic_has_an_execution(self):
        for topic in (EXECUTION_TOPIC, STATE_TOPIC + "/", STATE_TOPIC.upper(), "state", ""):
            self.assertIsNone(execution_publish(MqttPublish(topic, json.dumps({"state": "IDLE"}))), topic)

    def test_the_time_of_the_fleet_message_must_be_a_whole_number_and_not_a_boolean(self):
        def fleet(observed):
            return opcua_publish(MqttPublish(EXECUTION_TOPIC, json.dumps({"execution": "READY", "state": "IDLE", "observed_at": observed})))

        for bad in (True, False, 1.0, 1.5, "1", [], {}, None):
            self.assertIsNone(fleet(bad), repr(bad))
        for good in (0, 1, -1, 2**53):
            self.assertEqual(json.loads(fleet(good).payload)["observed_at"], good)

    def test_the_fleet_message_needs_the_execution_and_the_state_as_text(self):
        for execution, state in (("READY", None), (None, "IDLE"), ("READY", 1), (1, "IDLE"), (["READY"], "IDLE"), ("READY", True)):
            payload = json.dumps({"execution": execution, "state": state, "observed_at": 1})
            self.assertIsNone(opcua_publish(MqttPublish(EXECUTION_TOPIC, payload)), (execution, state))
        self.assertIsNone(opcua_publish(MqttPublish(EXECUTION_TOPIC, json.dumps({"observed_at": 1}))))
        self.assertIsNone(opcua_publish(MqttPublish(EXECUTION_TOPIC, None)))


class HeartbeatIntervalLimitTests(unittest.TestCase):
    def interval(self, raw):
        return interval_from_environment({HEARTBEAT_ENVIRONMENT: raw})

    def test_the_two_limits_are_kept_exactly_and_the_values_around_them_are_clamped(self):
        self.assertEqual(self.interval(str(MIN_INTERVAL_S)), MIN_INTERVAL_S)
        self.assertEqual(self.interval(str(MAX_INTERVAL_S)), MAX_INTERVAL_S)
        self.assertEqual(self.interval("0.999999"), MIN_INTERVAL_S)
        self.assertEqual(self.interval("1.000001"), 1.000001)
        self.assertEqual(self.interval("3599.5"), 3599.5)
        self.assertEqual(self.interval("3600.5"), MAX_INTERVAL_S)
        self.assertEqual(self.interval("5e-324"), MIN_INTERVAL_S)

    def test_a_number_that_overflows_or_is_not_finite_is_off(self):
        for raw in ("1e400", "-1e400", "Infinity", "+inf", "NaN", "-0", "0.0", "-0.5", "0x10", "1 0", "1,0", "ten"):
            self.assertEqual(self.interval(raw), 0.0, raw)

    def test_spaces_and_exponents_around_a_number_are_accepted(self):
        self.assertEqual(self.interval("  30  "), 30.0)
        self.assertEqual(self.interval("\t30\n"), 30.0)
        self.assertEqual(self.interval("3e1"), 30.0)
        self.assertEqual(self.interval("+30"), 30.0)


class ArtifactLimitTests(unittest.TestCase):
    def inspect_named(self, name, contents, **kwargs):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / name
            path.write_bytes(contents)
            return inspect_artifact(path, **kwargs)

    def test_an_empty_file_is_hashed_and_admitted_by_its_name(self):
        artifact = self.inspect_named("empty.gcode", b"")
        self.assertTrue(artifact.available)
        self.assertEqual((artifact.size_bytes, artifact.source_hint), (0, "unknown-slicer"))
        self.assertEqual(artifact.sha256, "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855")

    def test_a_zero_allowance_admits_only_an_empty_file(self):
        self.assertTrue(self.inspect_named("e.gcode", b"", max_bytes=0).available)
        refused = self.inspect_named("e.gcode", b"x", max_bytes=0)
        self.assertFalse(refused.available)
        self.assertEqual((refused.size_bytes, refused.sha256), (1, ""))

    def test_a_negative_allowance_refuses_even_an_empty_file(self):
        self.assertFalse(self.inspect_named("e.gcode", b"", max_bytes=-1).available)

    def test_the_names_are_read_without_regard_to_case_and_the_longest_suffix_wins(self):
        cases = (
            ("JOB.GCODE.3MF", PrintArtifactKind.FDM_GCODE_3MF),
            ("job.GCode", PrintArtifactKind.FDM_GCODE),
            ("job.3MF", PrintArtifactKind.PROJECT_3MF),
            ("job.CTB", PrintArtifactKind.RESIN_SLICE),
            ("job.gcode.txt", PrintArtifactKind.UNKNOWN),
            ("job.3mf.gcode", PrintArtifactKind.FDM_GCODE),
            ("gcode", PrintArtifactKind.UNKNOWN),
            (".gcode", PrintArtifactKind.UNKNOWN),
        )
        for name, kind in cases:
            self.assertEqual(self.inspect_named(name, b"x").kind, kind, name)

    def test_the_slicer_marker_is_read_up_to_the_last_byte_of_the_preview_and_no_further(self):
        marker = b"; OrcaSlicer"
        window = 65536
        inside = b"\n" * (window - len(marker)) + marker
        outside = b"\n" * (window - len(marker) + 1) + marker
        self.assertEqual(self.inspect_named("in.gcode", inside).source_hint, "OrcaSlicer")
        self.assertEqual(self.inspect_named("out.gcode", outside).source_hint, "unknown-slicer")

    def test_a_marker_in_a_file_that_is_not_plain_gcode_is_not_read(self):
        self.assertEqual(self.inspect_named("job.gcode.3mf", b"; OrcaSlicer").source_hint, "unknown-slicer")
        self.assertEqual(self.inspect_named("job.ctb", b"; OrcaSlicer").source_hint, "unknown-slicer")

    def test_bytes_that_are_not_text_do_not_stop_the_inspection(self):
        artifact = self.inspect_named("bin.gcode", bytes(range(256)) * 10)
        self.assertTrue(artifact.available)
        self.assertEqual(artifact.source_hint, "unknown-slicer")

    def test_a_candidate_that_is_not_a_path_fails_safely(self):
        for candidate in (None, 5, b"x", "", "\0"):
            artifact = inspect_artifact(candidate)
            self.assertFalse(artifact.available, repr(candidate))
            self.assertEqual(artifact.kind, PrintArtifactKind.UNKNOWN)


class ProfileLimitTests(unittest.TestCase):
    gcode = PrintArtifact(True, PrintArtifactKind.FDM_GCODE, PrintTechnology.FDM, "x", "m")

    def test_an_identifier_that_is_not_text_is_refused_instead_of_raised(self):
        for identifier in (None, 5, b"p", ["p"], True):
            profile = PrintProfile(identifier, PrintTechnology.FDM, frozenset({PrintArtifactKind.FDM_GCODE}))
            verdict = assess_artifact_profile(profile, self.gcode)
            self.assertFalse(verdict.profile_compatible, repr(identifier))
            self.assertFalse(verdict.execution_authorized, repr(identifier))
            self.assertIn("identifier", verdict.reason)

    def test_an_empty_set_of_accepted_kinds_refuses_everything(self):
        profile = PrintProfile("p", PrintTechnology.FDM, frozenset())
        verdict = assess_artifact_profile(profile, self.gcode)
        self.assertFalse(verdict.profile_compatible)
        self.assertIn("kind", verdict.reason)

    def test_an_unknown_technology_never_matches_even_when_the_kind_is_declared(self):
        profile = PrintProfile("p", PrintTechnology.UNKNOWN, frozenset({PrintArtifactKind.PROJECT_3MF}))
        project = PrintArtifact(True, PrintArtifactKind.PROJECT_3MF, PrintTechnology.UNKNOWN, "x", "m")
        self.assertTrue(assess_artifact_profile(profile, project).profile_compatible)
        self.assertFalse(assess_artifact_profile(profile, project).execution_authorized)
        self.assertFalse(assess_artifact_profile(profile, self.gcode).profile_compatible)

    def test_the_identifier_of_one_blank_character_of_each_kind_is_missing(self):
        for blank in ("\t", "\n", "\u00a0", "\u3000"):
            profile = PrintProfile(blank, PrintTechnology.FDM, frozenset({PrintArtifactKind.FDM_GCODE}))
            self.assertFalse(assess_artifact_profile(profile, self.gcode).profile_compatible, repr(blank))


if __name__ == "__main__":
    unittest.main()
