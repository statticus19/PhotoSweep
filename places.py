"""Build local Census place tiles. Supply PLACE_CACHE for offline builds."""
import os,json,math,urllib.request,pathlib,collections
states='01AL 02AK 04AZ 05AR 06CA 08CO 09CT 10DE 11DC 12FL 13GA 15HI 16ID 17IL 18IN 19IA 20KS 21KY 22LA 23ME 24MD 25MA 26MI 27MN 28MS 29MO 30MT 31NE 32NV 33NH 34NJ 35NM 36NY 37NC 38ND 39OH 40OK 41OR 42PA 44RI 45SC 46SD 47TN 48TX 49UT 50VT 51VA 53WA 54WV 55WI 56WY'.split()
names=dict(zip(states,'Alabama|Alaska|Arizona|Arkansas|California|Colorado|Connecticut|Delaware|District of Columbia|Florida|Georgia|Hawaii|Idaho|Illinois|Indiana|Iowa|Kansas|Kentucky|Louisiana|Maine|Maryland|Massachusetts|Michigan|Minnesota|Mississippi|Missouri|Montana|Nebraska|Nevada|New Hampshire|New Jersey|New Mexico|New York|North Carolina|North Dakota|Ohio|Oklahoma|Oregon|Pennsylvania|Rhode Island|South Carolina|South Dakota|Tennessee|Texas|Utah|Vermont|Virginia|Washington|West Virginia|Wisconsin|Wyoming'.split('|')))
def encode(n):
    n=2*n if n>=0 else -2*n-1
    out=''
    while n>=32:
        out+=chr(95+n%32)
        n//=32
    return out+chr(63+n)

def pack(ring):
    x=y=0
    out=[]
    for lon,lat in ring:
        a,b=math.floor(lon*100000+.5),math.floor(lat*100000+.5)
        out.extend([encode(a-x),encode(b-y)])
        x,y=a,b
    return ''.join(out)

def load(state):
    if os.getenv('PLACE_CACHE'):
        return json.loads((pathlib.Path(os.environ['PLACE_CACHE'])/(state+'.json')).read_text())
    url='https://raw.githubusercontent.com/uscensusbureau/citysdk/master/v2/GeoJSON/500k/2019/'+state[:2]+'/place.json'
    with urllib.request.urlopen(url,timeout=90) as stream:
        features=json.load(stream)['features']
    places=[]
    for feature in features:
        geo=feature['geometry']
        polys=geo['coordinates'] if geo['type']=='MultiPolygon' else [geo['coordinates']]
        places.append([feature['properties']['NAME'],[[pack(r) for r in p] for p in polys]])
    return places

def bounds(encoded):
    n=shift=0
    point=[0,0]
    low=[18000000]*2
    high=[-18000000]*2
    i=0
    for c in encoded:
        v=ord(c)-63
        n|=(v&31)<<shift
        if v>=32:
            shift+=5
            continue
        point[i]+=-(n//2)-1 if n%2 else n//2
        low[i]=min(low[i],point[i])
        high[i]=max(high[i],point[i])
        n=shift=0
        i=1-i
    return low+high

tiles=collections.defaultdict(list)
out=pathlib.Path('ui/places')
out.mkdir(exist_ok=True)
for state in states:
    for name,polys in load(state):
        code=names[state]
        name={'Lexington-Fayette':'Lexington','Louisville/Jefferson County metro government (balance)':'Louisville','Nashville-Davidson metropolitan government (balance)':'Nashville','Indianapolis city (balance)':'Indianapolis'}.get(name,name)
        for rings in polys:
            box=bounds(rings[0])
            for x in range(box[0]//200000,box[2]//200000+1):
                for y in range(box[1]//200000,box[3]//200000+1):
                    tiles[x,y].append([box,name+', '+code,rings])
for (x,y),rows in tiles.items():
    (out/f'{x}_{y}.json').write_text(json.dumps(rows,separators=(',',':')))
print(len(tiles),'offline place tiles')
