"""机型装配基准 command behaviour."""
from tests.office import Office


class Rules(Office):
    def test_drawing_matches_serial(self):
        result=self.call("find-socket",{"receiver":"ax40","position":"volume","serial":110})
        self.assertEqual(result["revision"],1)
        self.assertEqual(result["bulletin"],"A13")

    def test_drawing_excludes_uncovered_serial(self):
        code=self.reject(404,"find-socket",{"receiver":"ax40","position":"volume","serial":300})
        self.assertEqual(code,"not_found")
        self.assertEqual(len(self.durable("socket_drawings")),2)

    def test_narrow_revision_does_not_override_other_serials(self):
        body={"receiver":"ax40","position":"volume","low":150,"high":160,"fitting":"round",
              "diameter":6,"depth":12,"tolerance":0.2,"bulletin":"A30"}
        out=self.call("record-socket",body)
        self.assertEqual(out["revision"],2)
        self.assertEqual(self.call("find-socket",{"receiver":"ax40","position":"volume","serial":160})["fitting"],"round")
        self.assertEqual(self.call("find-socket",{"receiver":"ax40","position":"volume","serial":161})["fitting"],"d-flat")

    def test_withdrawal_stops_socket_checks(self):
        self.call("retire-receiver",{"receiver":"ax40","day":10,"bulletin":"W4"})
        code=self.reject(409,"find-socket",{"receiver":"ax40","position":"volume","serial":110})
        self.assertEqual(code,"receiver_retired")
        history=self.call("receiver-history",{"receiver":"ax40"})
        self.assertEqual(history["retirement"],{"day":10,"bulletin":"W4"})

    def test_unsupported_fitting_cannot_publish(self):
        body={"receiver":"ax40","position":"volume","low":150,"high":160,"fitting":"banana",
              "diameter":6,"depth":12,"tolerance":0.2,"bulletin":"A30"}
        self.assertEqual(self.reject(400,"record-socket",body),"bad_fitting")
        self.assertEqual(len(self.durable("socket_drawings")),2)

    def test_scope_description_is_durable(self):
        result=self.call("receiver-history",{"receiver":"ax40"})
        self.assertIsNone(result["retirement"])
        self.assertEqual(result["receiver"]["series"],"aurora")
        self.assertEqual(result["drawings"][0]["position"],"volume")

    def test_service_positions_use_only_matching_serial(self):
        lookup={"receiver":"ax40","serial":110}
        self.assertEqual(self.call("receiver-positions",lookup)[0]["position"],"volume")
        self.assertEqual(self.call("receiver-positions",{**lookup,"serial":300}),[])
        self.call("retire-receiver",{"receiver":"ax40","day":10,"bulletin":"W4"})
        self.assertEqual(self.reject(409,"receiver-positions",lookup),"receiver_retired")
