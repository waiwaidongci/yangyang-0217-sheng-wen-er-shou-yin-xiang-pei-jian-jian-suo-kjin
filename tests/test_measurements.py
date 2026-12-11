"""量测复核与样本隔离 command behaviour."""
from tests.office import Office


class Rules(Office):
    def test_missing_input_does_not_reuse_prior_reading(self):
        out=self.call("measure-part",{"part":"K1","at":102,"instrument":"C5","diameter":6})
        self.assertEqual(out["state"],"missing")
        live=self.call("measurement-status",{"part":"K1"})
        self.assertIsNone(live["diameter"])
        self.assertEqual(live["revision"],2)

    def test_revocation_records_reason(self):
        self.call("invalidate-measure",{"part":"K1","at":104,"reason":"bad calibration"})
        log=self.call("measurement-log",{"part":"K1"})
        self.assertEqual(log[0]["reason"],"bad calibration")
        self.assertEqual(log[0]["state"],"revoked")
        self.assertEqual(log[1]["state"],"accepted")

    def test_older_measurement_cannot_replace_newer(self):
        code=self.reject(409,"measure-part",{"part":"K1","at":100,"instrument":"C5"})
        self.assertEqual(code,"old_reading")
        self.assertEqual(self.call("measurement-status",{"part":"K1"})["revision"],1)

    def test_incompatible_calipers_disagree(self):
        self.call("measure-part",{"part":"K1","at":102,"instrument":"C5","fitting":"d-flat","depth":12,"diameter":6.4,"error":0.03})
        delta=self.call("compare-caliper",{"part":"K1","first":1,"second":2})
        self.assertEqual(delta["state"],"disagree")
        self.assertEqual(delta["difference"]["diameter"],0.4)

    def test_dirty_comparison_is_inconclusive(self):
        self.call("measure-part",{"part":"K1","at":102,"instrument":"C5"})
        out=self.call("compare-caliper",{"part":"K1","first":1,"second":2})
        self.assertEqual(out["reason"],"reading_missing_or_revoked")

    def test_fitting_profiles_are_not_interchangeable(self):
        code=self.reject(400,"measure-part",{"part":"K1","at":102,"instrument":"C5","fitting":"fake","diameter":6,"depth":12,"error":0.02})
        self.assertEqual(code,"bad_fitting")
        self.assertEqual(len([r for r in self.durable("part_readings") if r["part"]=="K1"]),1)

    def test_calibration_queue_degrades_missing_and_aging_differently(self):
        first=self.call("calibration-queue",{"since":101,"limit":10})
        self.assertEqual([(r["part"],r["reason"]) for r in first["queued"]],[("K2","missing")])
        later=self.call("calibration-queue",{"since":102,"limit":10})
        by_part={r["part"]:r["reason"] for r in later["queued"]}
        self.assertEqual(by_part,{"K1":"calibration_stale","K2":"missing"})
        self.call("sell-part",{"part":"K1","expected":1,"at":103,"reason":"retail sale"})
        active=self.call("calibration-queue",{"since":102,"limit":10})
        self.assertEqual([row["part"] for row in active["queued"]],["K2"])
