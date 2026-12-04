import hashlib
import json
from pathlib import Path
import struct
import tempfile
import unittest
import wave

import numpy as np
from rasterio.crs import CRS
from rasterio.warp import transform_geom
from water_geometry import build_water
from refine_water_mask import refine_mask
from build_turf_meshes import build as turf_build, tuft
from build_ambience import build as ambience_build, loop
from discover_lidar_dem import candidates, query_url


class SceneAssetTests(unittest.TestCase):
    def test_merged_water_preserves_area_and_holes(self):
        mask=np.ones((12,20),dtype=bool)
        mask[3:8,7:11]=False
        old=build_water(mask,(2000,1200),(2000,1200),lambda x,y:10+x/100)
        new=build_water(mask,(2000,1200),(2000,1200),lambda x,y:10+x/100,merge_runs=True)
        a,b=old['bodies'][0],new['bodies'][0]
        self.assertEqual(a['area_m2'],b['area_m2'])
        self.assertEqual(a['level_cm'],b['level_cm'])
        self.assertLess(b['mesh_quad_count'],a['mesh_quad_count'])
        v=np.array(b['vertices_cm']); t=np.array(b['triangles']).reshape(-1,3)
        cross=np.cross(v[t[:,1]]-v[t[:,0]],v[t[:,2]]-v[t[:,0]])[:,2]
        self.assertTrue(np.all(cross<0))
        self.assertAlmostEqual(-cross.sum()/20000,b['area_m2'])
        centroid=v[t].mean(axis=1)
        self.assertFalse(np.any((centroid[:,0]>-300)&(centroid[:,0]<100)&(centroid[:,1]>-300)&(centroid[:,1]<200)))

    def test_submeter_mask(self):
        crs=CRS.from_epsg(26917).to_wkt()
        g={'crs_wkt':crs,'origin_easting_m':400000,'origin_northing_m':3700000}
        course={'width':20,'depth':20,'spacing_m':1,'georeference':g}
        poly={'type':'Polygon','coordinates':[[[399995,3699995],[400005,3699995],[400005,3700005],[399995,3700005],[399995,3699995]]]}
        f={'features':[{'geometry':transform_geom(crs,'EPSG:4326',poly),'properties':{'surface':'water'}}]}
        mask=refine_mask(course,f,.5)
        self.assertEqual(mask.shape,(40,40))
        self.assertEqual(int(mask.sum()),400)
        with self.assertRaises(ValueError):
            refine_mask(course,{'features':[]})
        with self.assertRaises(ValueError):
            refine_mask(course,f,.01)
        url,bounds=query_url(course)
        self.assertIn('tnmaccess.nationalmap.gov',url)
        self.assertEqual(len(bounds),4)

    def test_grass_geometry(self):
        v,n,c,uv,t=tuft(1,28,.09,.065)
        self.assertEqual(len(t),140)
        self.assertLessEqual(int(t.max()),len(v)-1)
        self.assertTrue(np.allclose(np.linalg.norm(n,axis=1),1,atol=1e-6))
        self.assertTrue(np.all(c[v[:,1]==0,3]==0))
        self.assertTrue(np.array_equal(c[:,3],uv[:,1]))
        self.assertGreater(float(v[:,1].max()),.08)
        self.assertLess(float(v[:,1].max()),.13)

    def test_glb_structure_and_manifest(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)
            rows=turf_build(p)
            for entry in rows:
                raw=(p/entry['file']).read_bytes()
                self.assertEqual(hashlib.sha256(raw).hexdigest(),entry['sha256'])
                magic,version,size=struct.unpack_from('<4sII',raw)
                self.assertEqual((magic,version,size),(b'glTF',2,len(raw)))
                length,tag=struct.unpack_from('<I4s',raw,12)
                self.assertEqual(tag,b'JSON')
                doc=json.loads(raw[20:20+length])
                bin_length,bin_tag=struct.unpack_from('<I4s',raw,20+length)
                self.assertEqual(bin_tag,b'BIN\0')
                self.assertEqual(len(raw),28+length+bin_length)
                for view in doc['bufferViews']:
                    self.assertEqual(view['byteOffset']%4,0)
                    self.assertLessEqual(view['byteOffset']+view['byteLength'],bin_length)
                self.assertLessEqual(entry['triangle_count'],256)
            self.assertEqual(rows,turf_build(p))

    def test_audio_loop_and_files(self):
        for kind in ('wind','creek'):
            x=loop(123,kind,seconds=2,rate=24000)
            self.assertEqual(x.shape,(48000,))
            self.assertEqual(x.dtype,np.dtype('<i2'))
            self.assertTrue(np.array_equal(x,loop(123,kind,2,24000)))
            self.assertLessEqual(np.abs(x.astype(float)).max(),29491)
            self.assertGreater(np.std(x),100)
            self.assertLess(abs(int(x[-1])-int(x[0])),np.quantile(np.abs(np.diff(x.astype(float))),.999)*2)
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)
            manifest=ambience_build(p)
            for kind,entry in manifest.items():
                path=p/entry['file']
                with wave.open(str(path),'rb') as w:
                    self.assertEqual((w.getnchannels(),w.getsampwidth(),w.getframerate(),w.getnframes()),(1,2,24000,576000))
                self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(),entry['sha256'])

    def test_catalog_filter_and_truncation(self):
        item={'downloadURL':'https://example.org/dem.tif','title':'test DEM'}
        raw={'total':3,'items':[item,item,{'downloadURL':'https://example.org/readme.txt'}]}
        self.assertEqual(len(candidates(raw)),1)
        with self.assertRaises(ValueError):
            candidates({'total':5,'items':[item]})


if __name__=='__main__':
    unittest.main()
