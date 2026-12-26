"""Build the offline GeoNames index from a pinned reverse_geocoder data archive."""
import tarfile,csv,io,json,hashlib,sys,os
archive=sys.argv[1]
if hashlib.sha256(open(archive,'rb').read()).hexdigest()!='2a2e781b5f69376d922b78fe8978f1350c84fce0ddb07e02c834ecf98b57c75c':
    raise ValueError('Unexpected city dataset')
with tarfile.open(archive) as tf:
    source=tf.extractfile('reverse_geocoder-1.5.1/reverse_geocoder/rg_cities1000.csv')
    rows=csv.DictReader(io.TextIOWrapper(source,encoding='utf8'))
    points=[[float(r['lat']),float(r['lon']),', '.join(filter(None,[r['name'],r['admin1'] or r['cc']]))] for r in rows]
points.sort()
with open('ui/cities.json','w') as f:json.dump(points,f,ensure_ascii=False,separators=(',',':'))
