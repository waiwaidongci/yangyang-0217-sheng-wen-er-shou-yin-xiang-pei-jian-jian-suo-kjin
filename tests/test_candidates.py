"""配件兼容线索与多路归并 command behaviour."""
from tests.office import Office


class Rules(Office):
    def test_donor_and_crossref_corroborate_measurement(self):
        out=self.call("shortlist-parts",{"receiver":"ax40","serial":110,"position":"volume"})
        self.assertEqual(out["verified"][0]["part"],"K1")
        self.assertEqual(set(out["verified"][0]["sources"]),{"donor","crossref","measured"})
        self.assertEqual(out["excluded"]["unverified"],1)

    def test_withdrawn_crossref_is_removed_from_fusion(self):
        self.call("withdraw-crossref",{"link":"LX","reason":"model suffix mismatch"})
        body={"receiver":"ax40","serial":110,"position":"volume","part":"K1"}
        out=self.call("explain-candidate",body)
        self.assertEqual(set(out["sources"]),{"donor","measured"})
        self.assertEqual(out["priority"],700)

    def test_sales_do_not_readmit_parts_through_aliases(self):
        self.call("sell-part",{"part":"K1","expected":1,"at":102,"reason":"sold"})
        out=self.call("shortlist-parts",{"receiver":"ax40","serial":110,"position":"volume"})
        self.assertEqual(out["state"],"manual_check")
        self.assertEqual(out["verified"],[])

    def test_measurement_uncertainty_is_not_a_fit(self):
        self.call("measure-part",{"part":"K1","at":102,"instrument":"C7","fitting":"d-flat","diameter":6.18,"depth":12,"error":0.04})
        out=self.call("explain-candidate",{"receiver":"ax40","position":"volume","serial":110,"part":"K1"})
        self.assertEqual(out["state"],"uncertain")
        self.assertAlmostEqual(out["deviation"]["diameter"],0.18)

    def test_range_specific_source_is_not_reused(self):
        out=self.call("explain-candidate",{"receiver":"ax40","position":"volume","serial":180,"part":"K1"})
        self.assertNotIn("crossref",out["sources"])
        self.assertEqual(out["state"],"verified")

    def test_unmeasured_part_is_explained(self):
        out=self.call("explain-candidate",{"receiver":"ax40","position":"volume","serial":110,"part":"K2"})
        self.assertEqual(out["state"],"unverified")
        self.assertEqual(out["measurement_revision"],1)

    def test_coverage_counts_seller_evidence_and_measurement_gaps(self):
        body={"receiver":"ax40","position":"volume","serial":110}
        result=self.call("recall-coverage",body)
        self.assertEqual(result["bulletin"],"A13")
        self.assertEqual(result["measurement_states"],{"verified":1,"unverified":1})
        self.assertEqual(result["source_counts"],{"donor":1,"crossref":1,"measured":1})
        self.call("withdraw-crossref",{"link":"LX","reason":"suffix mismatch"})
        after=self.call("recall-coverage",body)
        self.assertEqual(after["source_counts"],{"donor":1,"measured":1})
        self.assertEqual(after["ready"],1)
