"""No species changes for mapped or planted records, no new positions."""
from pathlib import Path
import runpy
import unittest

functions=runpy.run_path(str(Path(__file__).resolve().parents[1]/
    "unreal/Content/Python/augusta_woodland.py"))
policy=functions["pine_dominant"]
height=functions["pine_height_cm"]


class Woodland(unittest.TestCase):
    def test_rebalances_synthetic_trees_only(self):
        synthetic=[dict(source="procedural_woodland",role="broadleaf" if i%10<3 else "pine",
                        location_cm=[i*157,i*139,1234],height_cm=1100) for i in range(3000)]
        authored=[dict(source="osm_tree",role="broadleaf",location_cm=[123,345,999],height_cm=950),
                  dict(source="planted",role="azalea_pink",location_cm=[222,333,456],height_cm=100)]
        trees=list(policy(synthetic+authored))
        self.assertEqual(len(trees),len(synthetic)+len(authored))
        self.assertEqual(trees[-2:],authored)
        self.assertEqual([t["location_cm"] for t in trees[:-2]],[t["location_cm"] for t in synthetic])
        self.assertEqual(sum(t["role"]=="broadleaf" for t in synthetic),900)
        retained=sum(t["role"]=="broadleaf" for t in trees[:-2])
        self.assertTrue(170<retained<280,retained)
        self.assertEqual(trees,list(policy(trees)))

    def test_mixed_heights_are_repeatable_and_only_reduce_unmapped_pines(self):
        homes=[dict(source="procedural_woodland",role="pine",
                    location_cm=[181*x,197*y,100],height_cm=1000)
               for x in range(50) for y in range(50)]
        altered=[height(t,True) for t in homes]
        self.assertEqual(altered,[height(t,True) for t in homes])
        self.assertGreater(len(set(altered)),300)
        self.assertTrue(all(1150<=z<=height(t) for t,z in zip(homes,altered)))
        lowered=sum(z<.92*height(t) for t,z in zip(homes,altered))
        self.assertTrue(250<lowered<1700,lowered)
        for src in ("osm_tree","authored","planted",None):
            item={**homes[100],"source":src}
            self.assertEqual(height(item,True),height(item,False))


if __name__=="__main__":
    unittest.main()
