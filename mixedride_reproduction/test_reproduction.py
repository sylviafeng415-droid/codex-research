"""Checks for substantive model and reporting failure modes."""
import copy
import unittest
from solve import load_data, route_metrics, audit


class ReproductionChecks(unittest.TestCase):
    def test_published_totals(self):
        for scenario, requests, regular, wheelchair in [("GE",57,114,0),("SE",64,52,12),("Mixed",115,166,12)]:
            data = load_data(scenario)
            self.assertEqual(len(data["pairs"]), requests)
            self.assertEqual(sum(data["regular"]), regular)
            self.assertEqual(sum(data["wheelchair"]), wheelchair)

    def test_paper_unloads_and_restores_candidate_bus(self):
        repo, paper = load_data("Mixed"), load_data("Mixed", "paper")
        self.assertEqual(len(repo["fleet"]),13)
        self.assertEqual(len(paper["fleet"]),14)
        for p, d in paper["pairs"]:
            self.assertEqual(paper["model_regular"][p], -paper["model_regular"][d])
            self.assertEqual(paper["model_wheelchair"][p], -paper["model_wheelchair"][d])

    def test_directed_cost_return_leg_and_tamper_detection(self):
        # Two students delivered between pickups: peak occupancy 1, total boarded 2.
        # Asymmetric costs catch reversed-arc bugs; nonzero depot return catches omission.
        matrix = [[0,2,3,4,5],[6,0,8,9,10],[11,12,0,14,15],
                  [16,17,18,0,20],[21,22,23,24,0]]
        data = dict(profile="paper", n=5, pairs=[[1,2],[3,4]], fleet=[(1,0)],
                    distance=matrix, duration=matrix, regular=[0,1,0,1,0],
                    wheelchair=[0]*5, model_regular=[0,1,-1,1,-1],
                    model_wheelchair=[0]*5, school={1:"a",2:"a",3:"b",4:"b"})
        nodes = [0,1,2,3,4,0]
        metrics = route_metrics(data,nodes)
        self.assertEqual(metrics["distance_m"],2+8+14+20+21)
        self.assertEqual(metrics["max_onboard_regular"],1)
        self.assertEqual(metrics["boarded_regular"],2)
        result = dict(objective=65, routes=[dict(vehicle=0,nodes=nodes,**metrics)])
        self.assertTrue(audit(data,result)[0]["passed"])
        bad = copy.deepcopy(result)
        bad["objective"] -= 21
        self.assertFalse(audit(data,bad)[0]["passed"])
        bad = copy.deepcopy(result)
        bad["routes"][0]["nodes"] = [0,1,2,0]
        self.assertFalse(audit(data,bad)[0]["passed"])
        badnodes = [0,1,3,2,4,0]
        bad = dict(objective=route_metrics(data,badnodes)["distance_m"],
                   routes=[dict(vehicle=0,nodes=badnodes,**route_metrics(data,badnodes))])
        self.assertFalse(audit(data,bad)[0]["passed"])
        # A nonmetric time matrix must still respect the paper's explicit lower bound.
        nonmetric = copy.deepcopy(data)
        nonmetric["duration"] = copy.deepcopy(matrix)
        nonmetric["duration"][1][2] = 6000
        measured = route_metrics(nonmetric,nodes)
        invalid = dict(objective=65,routes=[dict(vehicle=0,nodes=nodes,**measured)])
        self.assertFalse(audit(nonmetric,invalid)[0]["passed"])

    def test_mixed_boundary_school_aliases(self):
        data=load_data("Mixed")
        self.assertEqual(data["school"][57], "20259")
        self.assertEqual(data["school"][58], "15881")
        self.assertEqual(data["school"][83], "15881")
        self.assertEqual(data["school"][84], "20517")


if __name__ == "__main__":
    unittest.main()
