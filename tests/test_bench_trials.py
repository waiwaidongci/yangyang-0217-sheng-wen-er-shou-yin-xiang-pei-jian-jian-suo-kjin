"""装配试验记录与三版复验 command behaviour."""
from tests.office import Office


class Rules(Office):
    def test_successful_trial_binds_three_revisions(self):
        out=self.call("open-fit-trial",{"trial":"F","part":"K1","receiver":"ax40","position":"volume","serial":110,"note":"Bench B"})
        self.assertEqual(tuple(out[x] for x in ("stock_revision","drawing_revision","measurement_revision")),(1,1,1))
        closed=self.call("complete-fit-trial",{"trial":"F","at":104,"fits":True,"note":"smooth rotation"})
        self.assertEqual(closed["state"],"passed")
        self.assertEqual(closed["check"]["observation"],"smooth rotation")

    def test_dirty_part_cannot_open_trial(self):
        cmd={"trial":"F","part":"K2","receiver":"ax40","position":"volume","serial":110,"note":"Bench B"}
        self.assertEqual(self.reject(409,"open-fit-trial",cmd),"no_verified_fit")
        self.assertEqual(self.durable("fit_trials"),[])

    def test_new_drawing_invalidates_pending_fit(self):
        self.call("open-fit-trial",{"trial":"F","part":"K1","receiver":"ax40","position":"volume","serial":110,"note":"Bench B"})
        self.call("record-socket",{"receiver":"ax40","position":"volume","low":100,"high":180,"fitting":"round",
                                 "diameter":6,"depth":12,"tolerance":0.2,"bulletin":"X"})
        closed=self.call("complete-fit-trial",{"trial":"F","at":105,"fits":True,"note":"old drawing"})
        self.assertEqual(closed["state"],"stale")
        self.assertEqual(closed["check"]["observation"],"drawing_changed")

    def test_sold_part_is_visible_in_trial_review(self):
        self.call("open-fit-trial",{"trial":"F","part":"K1","receiver":"ax40","position":"volume","serial":110,"note":"Bench B"})
        self.call("sell-part",{"part":"K1","expected":1,"at":104,"reason":"counter sale"})
        review=self.call("review-fit-trials",{"receiver":"ax40"})
        self.assertEqual(review["blocked_pending"],1)
        self.assertEqual(review["trials"][0]["blocking_reason"],"part_unavailable")

    def test_cancel_releases_bench_slot(self):
        cmd={"trial":"F","part":"K1","receiver":"ax40","position":"volume","serial":110,"note":"Bench B"}
        self.call("open-fit-trial",cmd)
        self.assertEqual(self.reject(409,"open-fit-trial",{**cmd,"trial":"G"}),"constraint")
        closed=self.call("cancel-fit-trial",{"trial":"F","at":104,"reason":"fixture unavailable"})
        self.assertEqual(closed["state"],"cancelled")
        self.assertEqual(self.call("open-fit-trial",{**cmd,"trial":"G"})["state"],"pending")

    def test_human_failure_is_preserved(self):
        cmd={"trial":"F","part":"K1","receiver":"ax40","position":"volume","serial":110,"note":"Bench B"}
        self.call("open-fit-trial",cmd)
        finished=self.call("complete-fit-trial",{"trial":"F","at":103,"fits":False,"note":"faceplate rubs"})
        self.assertEqual(finished["state"],"failed")
        self.assertEqual(self.reject(409,"complete-fit-trial",{"trial":"F","at":104,"fits":True,"note":"retry"}),"trial_closed")

    def test_trial_summary_counts_only_checks_in_interval(self):
        self.call("open-fit-trial",{
            "trial":"M1","part":"K1","receiver":"ax40","position":"volume",
            "serial":110,"note":"Check alignment on bench 2",
        })
        self.call("complete-fit-trial",{"trial":"M1","at":111,"fits":True,"note":"normal"})
        present=self.call("completed-trials",{"receiver":"ax40","from":111,"to":112})
        self.assertEqual(present["results"],{"passed":1})
        self.assertEqual(present["checks"][0]["part"],"K1")
        self.assertEqual(present["checks"][0]["drawing_revision"],1)
        previous=self.call("completed-trials",{"receiver":"ax40","from":110,"to":111})
        self.assertEqual(previous["checks"],[])
