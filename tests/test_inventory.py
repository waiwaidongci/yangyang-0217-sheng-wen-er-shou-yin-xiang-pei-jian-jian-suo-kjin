"""实物台账及交易封存 command behaviour."""
from tests.office import Office


class Rules(Office):
    def test_intake_retains_donor_note(self):
        result=self.call("inspect-stock",{"part":"K1"})
        self.assertEqual(result["stock"]["donor"],"ax40")
        self.assertEqual(result["history"][0]["disposition"],"on_shelf")

    def test_sale_disables_second_transition(self):
        body={"part":"K1","expected":1,"at":102,"reason":"counter receipt"}
        self.assertEqual(self.call("sell-part",body)["disposition"],"sold")
        self.assertEqual(self.reject(409,"quarantine-part",{**body,"expected":2}),"part_unavailable")
        self.assertEqual(len([r for r in self.durable("stock_moves") if r["part"]=="K1"]),2)

    def test_transfer_updates_both_bins(self):
        out=self.call("transfer-part",{"part":"K1","bin":"Z2","expected":1,"at":102,"transfer":"T1"})
        self.assertEqual(out["revision"],2)
        old=self.call("stock-by-bin",{"bin":"A1"})
        self.assertNotIn("K1",{r["part"] for r in old["parts"]})
        new=self.call("stock-by-bin",{"bin":"Z2"})
        self.assertEqual(new["available"],1)
        self.assertEqual(new["parts"][0]["part"],"K1")

    def test_stale_sale_checks_location_revision(self):
        self.call("transfer-part",{"part":"K1","bin":"Z2","expected":1,"at":102,"transfer":"T1"})
        code=self.reject(409,"sell-part",{"part":"K1","expected":1,"at":103,"reason":"stale"})
        self.assertEqual(code,"stock_changed")
        self.assertEqual(self.call("inspect-stock",{"part":"K1"})["stock"]["disposition"],"on_shelf")

    def test_quarantine_requires_admin(self):
        code=self.reject(403,"quarantine-part",{"part":"K1","expected":1,"at":102,"reason":"damage"},"operator")
        self.assertEqual(code,"forbidden")
        self.assertEqual(self.call("inspect-stock",{"part":"K1"})["stock"]["revision"],1)

    def test_backdated_transfer_has_no_new_record(self):
        self.call("transfer-part",{"part":"K1","bin":"Z2","expected":1,"at":110,"transfer":"T1"})
        self.assertEqual(self.reject(409,"transfer-part",{"part":"K1","bin":"Z3","expected":2,"at":109,"transfer":"T2"}),"backdated_move")
        self.assertEqual(len(self.durable("bin_transfers")),1)

    def test_bin_summary_keeps_quarantined_parts_separate(self):
        self.call("quarantine-part",{"part":"K1","expected":1,"at":103,"reason":"cracked"})
        stock=self.call("inventory-bins",{"family":"volume"})
        self.assertEqual(stock["available"],1)
        self.assertEqual(stock["bins"][0]["quarantined"],1)
        self.assertEqual(stock["bins"][0]["traced"],1)
        self.assertEqual(stock["bins"][0]["sold"],0)
