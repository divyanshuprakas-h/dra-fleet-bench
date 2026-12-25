"""Negative controls for live DRA experiments. No kubeconfig required."""
import unittest
from unittest.mock import patch

import edges


class QuotaTests(unittest.TestCase):
    def setUp(self):
        self.target = "reserve-node-0000"
        self.pods = [{"spec": {"nodeName": self.target}}]
        self.admitted = {
            "conditions": [{"type": "Admitted", "status": "True"}],
            "admission": {"clusterQueue": "lab-eight", "podSetAssignments": [
                {"resourceUsage": {"example.com/gpu": "8"}}]}}

    def test_shortage_and_exhaustion_are_distinct(self):
        for cause in ("insufficient quota", "insufficient unused quota"):
            message = "couldn't assign flavors to pod set main: " + cause + " for example.com/gpu"
            status = {"conditions": [{"type": "QuotaReserved", "status": "False", "message": message}]}
            for expected in ("insufficient quota", "insufficient unused quota"):
                observed = edges.quota_evidence(status, [], True, self.target, expected)
                self.assertEqual(bool(observed), cause == expected)
            status["conditions"][0]["message"] = message.replace("example.com/gpu", "cpu")
            self.assertIsNone(edges.quota_evidence(status, [], True, self.target, cause))

    def test_pending_needs_evidence(self):
        self.assertIsNone(edges.quota_evidence({}, [], True, self.target, "insufficient quota"))
        for status, pods, suspended in ((self.admitted, [], True), ({}, self.pods, True), ({}, [], False)):
            with self.assertRaisesRegex(RuntimeError, "escaped"):
                edges.quota_evidence(status, pods, suspended, self.target, "insufficient quota")

    def test_recovery_checks_queue_usage_and_binding(self):
        check = lambda: edges.quota_evidence(self.admitted, self.pods, False, self.target, None)
        self.assertIn(self.target, check())
        self.pods[0]["spec"]["nodeName"] = "other"
        with self.assertRaises(RuntimeError):
            check()
        self.pods[0]["spec"]["nodeName"] = self.target
        self.admitted["admission"]["podSetAssignments"][0]["resourceUsage"][edges.RESOURCE] = "4"
        with self.assertRaises(RuntimeError):
            check()

    @patch("edges.get", return_value={"metadata": {"uid": "replacement"}})
    def test_recreated_job_cannot_pass(self, get):
        with self.assertRaisesRegex(RuntimeError, "replaced"):
            edges.observe("probe", "original", self.target)


class DeviceTests(unittest.TestCase):
    def test_toleration_is_on_the_device_request(self):
        _, first, blocked, _ = edges.device_case("tainted")
        _, second, allowed, _ = edges.device_case("tolerated")
        self.assertEqual(first["spec"]["devices"], second["spec"]["devices"])
        request = allowed["spec"]["devices"]["requests"][0]["exactly"]
        toleration, = request.pop("tolerations")
        self.assertEqual(toleration["key"], edges.TAINT)
        self.assertEqual(blocked["spec"], allowed["spec"])
        with self.assertRaisesRegex(RuntimeError, "taint dropped"):
            expected = first["spec"]["devices"][0]
            edges.assert_device(dict(expected, taints=[]), expected)

    def test_only_local_constrained_case_fits(self):
        for case, count in (("split", 2), ("local", 4), ("unrestricted", 2)):
            _, resource, claim, _ = edges.device_case(case)
            labels = [d["attributes"][edges.DOMAIN]["string"] for d in resource["spec"]["devices"]]
            self.assertEqual(labels.count("a"), count)
            constraints = claim["spec"]["devices"].get("constraints", [])
            self.assertEqual(constraints, [] if case == "unrestricted" else [{"matchAttribute": edges.DOMAIN}])
