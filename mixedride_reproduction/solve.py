"""Li & Chow routing reproduction on the authors' published OD matrices.

repo: preserve the published optimization model (including its discrepancies).
paper: implement distance objective, unloading, per-request ride limit and Table 2 fleet.
Neither profile reconstructs the unpublished ArcGIS stop-selection inputs.
"""
from __future__ import annotations

import argparse
import ast
import csv
import hashlib
import json
import math
import platform
import time
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent
FLEET_SE = [(18, 0)] + [(9, 3)] * 4 + [(15, 5)] * 2
FLEET_GE = [(18, 0)] * 6 + [(30, 0)]


def literal(path):
    return ast.literal_eval(Path(path).read_text())


def load_data(scenario, profile="repo", root=None):
    base = Path(root or ROOT / "upstream")
    folder = base / "Input" / scenario
    if scenario == "SE":
        df, tf = "od_matrix.txt", "od_matrix_duration.txt"
    else:
        suffix = "GE" if scenario == "GE" else "Mixed_new"
        df, tf = f"od_matrix_distance_{suffix}.txt", f"od_matrix_duration_{suffix}.txt"
    matrices = []
    for name in (df, tf):
        raw = literal(folder / name)
        if not raw or any(len(row) != len(raw) for row in raw):
            raise ValueError(f"Non-square matrix: {name}")
        if any(not math.isfinite(v) or v < 0 or int(v) != v for row in raw for v in row):
            raise ValueError(f"Matrix requires nonnegative integer-valued entries: {name}")
        matrices.append([[int(v) for v in row] for row in raw])
    distance, duration = matrices
    n = len(distance)
    if len(duration) != n:
        raise ValueError("Matrix dimensions differ")
    if scenario == "SE":
        # Read only literal assignments; never import/execute upstream scripts.
        source = ast.parse((base / "RouteGeneration_Scripts/SE_RouteGeneration.py").read_text())
        values = {}
        for node in source.body:
            if isinstance(node, ast.Assign) and isinstance(node.targets[0], ast.Name):
                key = node.targets[0].id
                if key in {"s_demand", "s_demand_w", "pickups_deliveries"}:
                    values[key] = ast.literal_eval(node.value)
        regular = [0] * 65 + values["s_demand"]
        wheelchair = [0] * 65 + values["s_demand_w"]
        pairs = values["pickups_deliveries"]
        fleet = FLEET_SE.copy()
    elif scenario == "GE":
        regular = literal(folder / "Demand_list_GE.txt")
        wheelchair = [0] * n
        pairs = literal(folder / "PD_list_GE.txt")
        fleet = FLEET_GE.copy()
    else:
        regular = literal(folder / "Demand_Re_Mixed.txt")
        wheelchair = literal(folder / "Demand_WC_Mixed.txt")
        pairs = literal(folder / "PD_list_Mixed.txt")
        fleet = FLEET_SE + [(18, 0)] * 6
        if profile == "paper":
            fleet += [(30, 0)]
    if len(regular) != n or len(wheelchair) != n:
        raise ValueError("Demand length differs from matrix")
    flat = [v for pair in pairs for v in pair]
    if Counter(flat) != Counter(range(1, n)):
        raise ValueError("Pickup/delivery pairs must partition all nondepot nodes")
    for p, d in pairs:
        if regular[d] or wheelchair[d] or regular[p] + wheelchair[p] <= 0:
            raise ValueError("Unexpected published demand encoding")
    school = {}
    for p, d in pairs:
        if scenario == "GE":
            school[d] = "15881" if d <= 26 else "20259"
        elif scenario == "SE":
            school[d] = "20259" if d <= 32 else "20517"
        else:
            school[d] = "20259" if d <= 57 else "15881" if d <= 83 else "20517"
        school[p] = school[d]
    # Cross-check alias groups using exact rows and columns of both OD matrices.
    for matrix in matrices:
        groups = {}
        for _, d in pairs:
            groups.setdefault(school[d], []).append(d)
        for group in groups.values():
            a = group[0]
            for b in group[1:]:
                if matrix[a] != matrix[b] or any(row[a] != row[b] for row in matrix):
                    raise ValueError("School alias grouping contradicts OD data")
    model_regular, model_wheelchair = regular.copy(), wheelchair.copy()
    if profile == "paper":
        for p, d in pairs:
            model_regular[d] = -regular[p]
            model_wheelchair[d] = -wheelchair[p]
    return dict(scenario=scenario, profile=profile, distance=distance, duration=duration,
                regular=regular, wheelchair=wheelchair, pairs=pairs, fleet=fleet,
                model_regular=model_regular, model_wheelchair=model_wheelchair,
                school=school, n=n)


def route_metrics(data, nodes):
    """Recompute all values directly from raw directed OD matrices."""
    seconds = meters = 0
    clock = [0]
    for a, b in zip(nodes, nodes[1:]):
        meters += data["distance"][a][b]
        seconds += data["duration"][a][b]
        clock.append(seconds)
    actual_r = actual_w = model_r = model_w = 0
    max_r = max_w = 0
    rows = []
    deliveries = {d: p for p, d in data["pairs"]}
    for pos, node in enumerate(nodes):
        before_r, before_w = actual_r, actual_w
        if node in deliveries:
            pickup = deliveries[node]
            actual_r -= data["regular"][pickup]
            actual_w -= data["wheelchair"][pickup]
        else:
            actual_r += data["regular"][node]
            actual_w += data["wheelchair"][node]
        model_r += data["model_regular"][node]
        model_w += data["model_wheelchair"][node]
        max_r, max_w = max(max_r, actual_r), max(max_w, actual_w)
        rows.append(dict(sequence=pos, node=node, school=data["school"].get(node, "depot"),
                         event="depot" if node == 0 else "delivery" if node in deliveries else "pickup",
                         arrival_s=clock[pos], regular_before=before_r, wheelchair_before=before_w,
                         regular_after=actual_r, wheelchair_after=actual_w,
                         model_regular_after=model_r, model_wheelchair_after=model_w,
                         accumulated_distance_m=sum(data["distance"][a][b] for a, b in zip(nodes[:pos], nodes[1:pos+1]))))
    return dict(distance_m=meters, duration_s=seconds, max_onboard_regular=max_r,
                max_onboard_wheelchair=max_w, boarded_regular=sum(data["regular"][v] for v in nodes),
                boarded_wheelchair=sum(data["wheelchair"][v] for v in nodes), events=rows)


def audit(data, result):
    """Independent of the OR-Tools assignment: audit exported paths and objective."""
    errors = []
    location = {}
    total_distance = total_time = max_distance = used = 0
    request_rows = []
    direct_time_inconsistencies = []
    if len(result["routes"]) != len(data["fleet"]):
        errors.append("Wrong number of vehicle records")
    if "fleet" in result and [tuple(v) for v in result["fleet"]] != data["fleet"]:
        errors.append("Exported fleet differs from scenario configuration")
    for expected_vid, route in enumerate(result["routes"]):
        vid = route["vehicle"]
        nodes = route["nodes"]
        if vid != expected_vid or vid >= len(data["fleet"]):
            errors.append("Invalid vehicle id/order")
            continue
        if len(nodes) < 2 or nodes[0] != 0 or nodes[-1] != 0 or 0 in nodes[1:-1]:
            errors.append(f"Vehicle {vid}: invalid depot sequence")
        if any(not isinstance(v, int) or not 0 <= v < data["n"] for v in nodes):
            errors.append(f"Vehicle {vid}: invalid node")
            continue
        metric = route_metrics(data, nodes)
        if route.get("events") != metric["events"]:
            errors.append(f"Vehicle {vid}: exported stop events differ from recomputed values")
        for key in ("distance_m", "duration_s", "max_onboard_regular", "max_onboard_wheelchair",
                    "boarded_regular", "boarded_wheelchair"):
            if route[key] != metric[key]:
                errors.append(f"Vehicle {vid}: incorrect exported {key}")
        total_distance += metric["distance_m"]
        total_time += metric["duration_s"]
        max_distance = max(max_distance, metric["distance_m"])
        used += int(len(nodes) > 2)
        cr, cw = data["fleet"][vid]
        for event in metric["events"]:
            node = event["node"]
            if node:
                if node in location:
                    errors.append(f"Node {node} visited more than once")
                location[node] = (vid, event["sequence"], event["arrival_s"])
            if not (0 <= event["regular_after"] <= cr and 0 <= event["wheelchair_after"] <= cw):
                errors.append(f"Vehicle {vid}: actual onboard capacity violation at {node}")
            if not (0 <= event["model_regular_after"] <= cr and 0 <= event["model_wheelchair_after"] <= cw):
                errors.append(f"Vehicle {vid}: model capacity violation at {node}")
        if metric["events"][-1]["regular_after"] or metric["events"][-1]["wheelchair_after"]:
            errors.append(f"Vehicle {vid}: passengers remain at end")
        if data["profile"] == "repo" and metric["duration_s"] > 5400:
            errors.append(f"Vehicle {vid}: route time exceeds 5400s")
    if set(location) != set(range(1, data["n"])):
        errors.append("Some nodes are missing")
    for p, d in data["pairs"]:
        if p not in location or d not in location:
            continue
        vp, sp, tp = location[p]
        vd, sd, td = location[d]
        if vp != vd or sp >= sd:
            errors.append(f"Request {p}->{d}: vehicle/precedence violation")
        if td-tp < 0 or td-tp > 5400:
            errors.append(f"Request {p}->{d}: ride time violation")
        if td-tp < data["duration"][p][d]:
            direct_time_inconsistencies.append(dict(pickup=p, delivery=d, ride_time_s=td-tp,
                                                     direct_time_s=data["duration"][p][d]))
            if data["profile"] == "paper":
                errors.append(f"Request {p}->{d}: below Eq. (24) direct travel lower bound")
        request_rows.append(dict(pickup=p, delivery=d, school=data["school"][p], vehicle=vp,
                                 regular=data["regular"][p], wheelchair=data["wheelchair"][p],
                                 pickup_time_s=tp, delivery_time_s=td, ride_time_s=td-tp))
    expected_obj = total_distance + (100 * max_distance if data["profile"] == "repo" else 0)
    if result["objective"] != expected_obj:
        errors.append(f"Objective mismatch: {result['objective']} != {expected_obj}")
    return dict(passed=not errors, errors=errors, nodes_checked=len(location),
                requests_checked=len(request_rows), students_checked=sum(data["regular"])+sum(data["wheelchair"]),
                used_vehicles=used, total_distance_m=total_distance, total_duration_s=total_time,
                maximum_route_distance_m=max_distance,
                direct_time_inconsistencies=direct_time_inconsistencies,
                maximum_ride_time_s=max((x["ride_time_s"] for x in request_rows), default=0),
                objective_recomputed=expected_obj), request_rows


def solve(data, seconds=60, solution_limit=None):
    import ortools
    from ortools.constraint_solver import pywrapcp, routing_enums_pb2
    count = len(data["fleet"])
    manager = pywrapcp.RoutingIndexManager(data["n"], count, 0)
    routing = pywrapcp.RoutingModel(manager)
    def distance_callback(a, b):
        return data["distance"][manager.IndexToNode(a)][manager.IndexToNode(b)]
    def time_callback(a, b):
        return data["duration"][manager.IndexToNode(a)][manager.IndexToNode(b)]
    dc = routing.RegisterTransitCallback(distance_callback)
    tc = routing.RegisterTransitCallback(time_callback)
    routing.SetArcCostEvaluatorOfAllVehicles(dc)
    routing.AddDimension(dc, 0, 1800000000000, True, "Distance")
    distance_dim = routing.GetDimensionOrDie("Distance")
    if data["profile"] == "repo":
        distance_dim.SetGlobalSpanCostCoefficient(100)
    # Paper limits each passenger's ride; repo limits the entire route.
    horizon = 5400 if data["profile"] == "repo" else data["n"] * max(map(max, data["duration"])) + 1
    routing.AddDimension(tc, 0, horizon, True, "Time")
    time_dim = routing.GetDimensionOrDie("Time")
    callbacks = []
    for dim, demand_key, col in [("Regular", "model_regular", 0), ("Wheelchair", "model_wheelchair", 1)]:
        def demand_callback(index, key=demand_key):
            return data[key][manager.IndexToNode(index)]
        callbacks.append(demand_callback)
        idx = routing.RegisterUnaryTransitCallback(demand_callback)
        routing.AddDimensionWithVehicleCapacity(idx, 0, [f[col] for f in data["fleet"]], True, dim)
    # Rank establishes strict ordering even for zero-distance co-located aliases.
    if data["profile"] == "paper":
        one = routing.RegisterTransitCallback(lambda a, b: 1)
        routing.AddDimension(one, 0, data["n"] + 1, True, "Rank")
        rank = routing.GetDimensionOrDie("Rank")
    solver = routing.solver()
    for p, d in data["pairs"]:
        pi, di = manager.NodeToIndex(p), manager.NodeToIndex(d)
        routing.AddPickupAndDelivery(pi, di)
        solver.Add(routing.VehicleVar(pi) == routing.VehicleVar(di))
        if data["profile"] == "repo":
            solver.Add(distance_dim.CumulVar(pi) <= distance_dim.CumulVar(di))
        else:
            solver.Add(rank.CumulVar(pi) < rank.CumulVar(di))
            solver.Add(time_dim.CumulVar(di) - time_dim.CumulVar(pi) <= 5400)
            solver.Add(time_dim.CumulVar(di) - time_dim.CumulVar(pi) >= data["duration"][p][d])
    params = pywrapcp.DefaultRoutingSearchParameters()
    params.first_solution_strategy = routing_enums_pb2.FirstSolutionStrategy.PARALLEL_CHEAPEST_INSERTION
    params.local_search_metaheuristic = routing_enums_pb2.LocalSearchMetaheuristic.SIMULATED_ANNEALING
    params.time_limit.FromMilliseconds(round(seconds * 1000))
    if solution_limit:
        params.solution_limit = solution_limit
    history = []
    start = time.monotonic()
    def incumbent():
        objective = routing.CostVar().Value()
        if not history or objective < history[-1]["objective"]:
            history.append(dict(seconds=round(time.monotonic()-start, 6), objective=objective))
    routing.AddAtSolutionCallback(incumbent)
    assignment = routing.SolveWithParameters(params)
    elapsed = time.monotonic()-start
    result = dict(scenario=data["scenario"], profile=data["profile"], ortools_version=ortools.__version__,
                  python_version=platform.python_version(), platform=platform.platform(),
                  search_limit_s=seconds, solution_limit=solution_limit, elapsed_s=elapsed,
                  solver_status=int(routing.status()), fleet=data["fleet"], history=history,
                  search_parameters=str(params), scope="routing on published preselected stops",
                  implementation_file_sha256_at_collection=hashlib.sha256(Path(__file__).read_bytes()).hexdigest())
    if assignment is None:
        result.update(status="NO_SOLUTION_FOUND", routes=[])
        return result
    result.update(status="FEASIBLE_HEURISTIC", objective=assignment.ObjectiveValue(), routes=[])
    for vid in range(count):
        index = routing.Start(vid)
        nodes = []
        while not routing.IsEnd(index):
            nodes.append(manager.IndexToNode(index))
            index = assignment.Value(routing.NextVar(index))
        nodes.append(manager.IndexToNode(index))
        metric = route_metrics(data, nodes)
        # Independent recomputation must agree with solver's end cumulatives.
        assert metric["duration_s"] == assignment.Value(time_dim.CumulVar(index))
        assert metric["distance_m"] == assignment.Value(distance_dim.CumulVar(index))
        result["routes"].append(dict(vehicle=vid, nodes=nodes, **metric))
    return result


def write_csv(path, rows):
    if not rows:
        return
    with Path(path).open("w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def save_result(data, result, output):
    output = Path(output)
    output.mkdir(parents=True, exist_ok=True)
    stem = f"{data['profile']}_{data['scenario']}"
    if result["status"] == "FEASIBLE_HEURISTIC":
        checks, requests = audit(data, result)
        result["audit"] = checks
        write_csv(output / f"{stem}_requests.csv", requests)
        write_csv(output / f"{stem}_events.csv", [dict(vehicle=r["vehicle"], **e) for r in result["routes"] for e in r["events"]])
        write_csv(output / f"{stem}_routes.csv", [dict(vehicle=r["vehicle"],
                  standard_capacity=data["fleet"][r["vehicle"]][0], wheelchair_capacity=data["fleet"][r["vehicle"]][1],
                  distance_m=r["distance_m"], duration_s=r["duration_s"], boarded_regular=r["boarded_regular"],
                  boarded_wheelchair=r["boarded_wheelchair"], max_onboard_regular=r["max_onboard_regular"],
                  max_onboard_wheelchair=r["max_onboard_wheelchair"], nodes=" -> ".join(map(str,r["nodes"]))) for r in result["routes"]])
    (output / f"{stem}.json").write_text(json.dumps(result, indent=2, ensure_ascii=False))
    write_csv(output / f"{stem}_history.csv", result["history"])
    if result.get("audit", {}).get("passed") is False:
        raise RuntimeError(result["audit"]["errors"])
    print(json.dumps(dict(scenario=data["scenario"], profile=data["profile"], status=result["status"],
                          elapsed_s=round(result["elapsed_s"],2), **result.get("audit",{})), ensure_ascii=False), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scenario", choices=["GE", "SE", "Mixed", "all"], default="all")
    parser.add_argument("--profile", choices=["repo", "paper", "both"], default="repo")
    parser.add_argument("--seconds", type=float, default=60)
    parser.add_argument("--solution-limit", type=int)
    parser.add_argument("--output", type=Path, default=ROOT / "results/quick")
    args = parser.parse_args()
    if args.seconds <= 0 or args.solution_limit is not None and args.solution_limit <= 0:
        parser.error("Limits must be positive")
    for profile in (["repo", "paper"] if args.profile == "both" else [args.profile]):
        for scenario in (["GE", "SE", "Mixed"] if args.scenario == "all" else [args.scenario]):
            data = load_data(scenario, profile)
            print(f"START {profile}/{scenario}: {data['n']} nodes, {len(data['pairs'])} requests, {len(data['fleet'])} vehicles", flush=True)
            save_result(data, solve(data, args.seconds, args.solution_limit), args.output)


if __name__ == "__main__":
    main()
