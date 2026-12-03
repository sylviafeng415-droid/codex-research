import tempfile,unittest,json
from pathlib import Path
import numpy as np
from distribution_experiment import generate_population,geometry,diagnostics,FAMILIES
from address_density_experiment import spatial_frame,worker


class DistributionTests(unittest.TestCase):
    def test_nested_matched_schools_and_bounds(self):
        _,schools,_,_,bounds=spatial_frame();tags=None
        for family in FAMILIES:
            pool=generate_population(family,1200,20261127)
            self.assertEqual(pool[:50],generate_population(family,50,20261127))
            self.assertNotEqual(pool[:50],generate_population(family,50,20261128))
            coordinates=np.array([[s['x'],s['y']] for s in pool])
            self.assertTrue(((coordinates>=bounds[0])&(coordinates<=bounds[1])).all())
            if tags is None:tags=[s['school'] for s in pool]
            else:self.assertEqual(tags,[s['school'] for s in pool])
            self.assertEqual(len({s['id'] for s in pool}),1200)

    def test_shapes_have_the_intended_geometric_signatures(self):
        _,schools,xy,_,bounds=spatial_frame()
        d={f:diagnostics(generate_population(f,1200,20261127),bounds,schools,xy) for f in FAMILIES}
        self.assertLess(d['uniform']['十乘十网格方差均值比'],2)
        self.assertGreater(d['clustered']['十乘十网格方差均值比'],10)
        self.assertGreater(d['ribbon']['坐标主次轴方差比'],100)
        self.assertLess(d['clustered']['平均最近邻距离_m'],d['uniform']['平均最近邻距离_m'])

    def test_worker_uses_override_and_preserves_mode_pairing_on_resume(self):
        with tempfile.TemporaryDirectory() as d:
            pool=generate_population('uniform',9,123);meta=geometry('uniform')
            task=('uniform_123',123,[9],25,d,1,1,[0],0)
            worker(task,pool_override=pool,population_metadata=meta)
            group=Path(d)/'uniform_123_C25'
            cluster=json.loads((group/'N9_cluster/instance.json').read_text());door=json.loads((group/'N9_door/instance.json').read_text())
            for inst in [cluster,door]:
                self.assertEqual([(s['x'],s['y'],s['school']) for s in inst['students']],[(s['x'],s['y'],s['school']) for s in pool])
                self.assertEqual(inst['population_metadata'],meta)
            worker(task,pool_override=pool,population_metadata=meta)
            self.assertEqual(len(json.loads((group/'runs.json').read_text())),2)


if __name__=='__main__':unittest.main()
