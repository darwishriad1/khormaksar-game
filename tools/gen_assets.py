#!/usr/bin/env python3
"""Generate v2 game assets for Khormaksar APK from cached OSM data.
World coords: x=east, z=-north (matches game), y=up, metres 1:1.
Outputs into assets/game/v2/ :
  ground/upper/roofs  .pos .uv .idx .col   (facade geometry w/ UVs + tints)
  markings.pos/.idx                        (road centre dashes + edge lines)
  colliders.f32                            (building AABBs minx,minz,maxx,maxz)
  graph.json                               (road network nodes/edges)
  props.json                               (palms, lamps, signals, roof tanks)
Data: (c) OpenStreetMap contributors, ODbL.
"""
import gzip, json, math, os, random, struct
from collections import defaultdict

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "assets/game/v2")
CACHE = os.path.expanduser("~/workspace/khormaksar-unity/Tools/khormaksar_osm_cache.json.gz")
CENTER_LAT, CENTER_LON = 12.810, 45.037
EARTH_R = 6371008.8
COS_LAT = math.cos(math.radians(CENTER_LAT))

def proj(lat, lon):
    return (EARTH_R * COS_LAT * math.radians(lon - CENTER_LON),
            -EARTH_R * math.radians(lat - CENTER_LAT))  # z = -north

HEIGHTS = {"apartments":15,"residential":10.5,"house":6.5,"detached":6.5,
 "terrace":7.5,"dormitory":12,"commercial":7,"retail":6,"office":12,
 "hotel":15,"school":7.5,"university":12,"hospital":12,"mosque":9,
 "industrial":7,"warehouse":7,"government":10.5,"civic":9,"public":9,
 "garage":3,"shed":2.8,"kiosk":3.2}
ROAD_W = {"motorway":16,"motorway_link":7,"trunk":15,"trunk_link":7,
 "primary":14,"primary_link":7,"secondary":11,"secondary_link":6.5,
 "tertiary":9,"tertiary_link":6,"unclassified":7,"residential":6.5,
 "living_street":5,"service":4,"pedestrian":4.5}
MAJOR = {"motorway","trunk","primary","secondary","tertiary",
         "motorway_link","trunk_link","primary_link","secondary_link","tertiary_link"}
TINTS = [(0.96,0.94,0.90),(0.93,0.87,0.76),(0.90,0.82,0.68),(0.85,0.76,0.62),
         (0.92,0.88,0.82),(0.88,0.80,0.72),(0.94,0.90,0.84),(0.82,0.74,0.64),
         (0.90,0.84,0.78),(0.86,0.78,0.66)]

def ring_area(r):
    a = 0.0
    for i in range(len(r)-1):
        a += r[i][0]*r[i+1][1] - r[i+1][0]*r[i][1]
    return a/2

def earclip(pts):
    """Triangulate simple polygon (no repeated last point). Returns index triples."""
    n = len(pts)
    if n < 3: return []
    idx = list(range(n))
    if ring_area(pts + [pts[0]]) < 0: idx.reverse()
    def cross(a,b,c):
        return (b[0]-a[0])*(c[1]-a[1]) - (b[1]-a[1])*(c[0]-a[0])
    def inside(p,a,b,c):
        d1 = cross(a,b,p); d2 = cross(b,c,p); d3 = cross(c,a,p)
        return d1 >= -1e-9 and d2 >= -1e-9 and d3 >= -1e-9
    tris = []; guard = 0
    while len(idx) > 3 and guard < 10000:
        guard += 1; clipped = False
        for i in range(len(idx)):
            a,b,c = pts[idx[i-1]], pts[idx[i]], pts[idx[(i+1)%len(idx)]]
            if cross(a,b,c) <= 1e-9: continue
            if any(inside(pts[j],a,b,c) for j in idx if j not in (idx[i-1],idx[i],idx[(i+1)%len(idx)])):
                continue
            tris.append((idx[i-1],idx[i],idx[(i+1)%len(idx)]))
            del idx[i]; clipped = True; break
        if not clipped: break
    if len(idx) == 3: tris.append(tuple(idx))
    return tris

class Geo:
    def __init__(self): self.pos=[]; self.uv=[]; self.col=[]; self.idx=[]
    def quad(self, p, uv, col):
        b = len(self.pos)//3
        for pt in p: self.pos += pt
        for t in uv: self.uv += t
        for _ in p: self.col += col
        self.idx += [b,b+1,b+2, b,b+2,b+3]
    def tri(self, p, uv, col):
        b = len(self.pos)//3
        for pt in p: self.pos += pt
        for t in uv: self.uv += t
        for _ in p: self.col += col
        self.idx += [b,b+1,b+2]
    def save(self, name, uv=True):
        # positions quantized to decimetres (int16), uv to 0.01
        with open(os.path.join(OUT,name+".pos"),"wb") as f:
            f.write(struct.pack("<%dh"%len(self.pos),
                     *[max(-32767,min(32767,round(v*10))) for v in self.pos]))
        if uv:
            with open(os.path.join(OUT,name+".uv"),"wb") as f:
                f.write(struct.pack("<%dh"%len(self.uv),
                         *[max(-32767,min(32767,round(v*100))) for v in self.uv]))
        with open(os.path.join(OUT,name+".col"),"wb") as f:
            f.write(bytes(int(max(0,min(1,c))*255) for c in self.col))
        with open(os.path.join(OUT,name+".idx"),"wb") as f:
            f.write(struct.pack("<%dI"%len(self.idx), *self.idx))
        print(name, "verts", len(self.pos)//3, "tris", len(self.idx)//3)

def main():
    os.makedirs(OUT, exist_ok=True)
    data = json.load(gzip.open(CACHE,"rt"))
    els = data["response"]["elements"]
    rng = random.Random(43)
    ground, upper, roofs = Geo(), Geo(), Geo()
    colliders = []; tanks = []
    nb = 0
    for el in els:
        tags = el.get("tags") or {}
        if el["type"] != "way" or "building" not in tags: continue
        geom = el.get("geometry") or []
        ring = [proj(g["lat"], g["lon"]) for g in geom]
        if len(ring) < 4: continue
        if ring[0] == ring[-1]: ring = ring[:-1]
        if len(ring) < 3 or abs(ring_area(ring+[ring[0]])) < 10: continue
        h = None
        try: h = float(tags.get("height") or 0) or None
        except ValueError: pass
        if not h:
            try:
                lv = float(tags.get("building:levels") or 0)
                if lv: h = lv*3.2
            except ValueError: pass
        if not h:
            h = HEIGHTS.get(tags["building"], 8.0) + ((el["id"] % 3)-1)*1.6
        h = min(max(h, 2.8), 60.0)
        tint = TINTS[el["id"] % len(TINTS)]
        gh = min(3.4, h)  # ground floor band
        # walls
        dist = 0.0
        for i in range(len(ring)):
            x0,z0 = ring[i]; x1,z1 = ring[(i+1)%len(ring)]
            seg = math.hypot(x1-x0, z1-z0)
            if seg < 0.3: continue
            u0, u1 = dist/8.0, (dist+seg)/8.0
            ground.quad([(x0,0,z0),(x1,0,z1),(x1,gh,z1),(x0,gh,z0)],
                        [(u0,0),(u1,0),(u1,1),(u0,1)], tint)
            if h > gh + 0.4:
                uu0, uu1 = dist/9.0, (dist+seg)/9.0
                upper.quad([(x0,gh,z0),(x1,gh,z1),(x1,h,z1),(x0,h,z0)],
                           [(uu0,gh/3.1),(uu1,gh/3.1),(uu1,h/3.1),(uu0,h/3.1)], tint)
            dist += seg
        # roof + parapet lip
        rc = tuple(c*0.72 for c in tint)
        for a,b,c in earclip(ring):
            roofs.tri([(ring[a][0],h,ring[a][1]),(ring[b][0],h,ring[b][1]),
                       (ring[c][0],h,ring[c][1])],
                      [(ring[a][0]/8,ring[a][1]/8),(ring[b][0]/8,ring[b][1]/8),
                       (ring[c][0]/8,ring[c][1]/8)], rc)
        xs = [p[0] for p in ring]; zs = [p[1] for p in ring]
        colliders.append((min(xs),min(zs),max(xs),max(zs)))
        if h > 6 and (max(xs)-min(xs)) > 7 and (max(zs)-min(zs)) > 7 and rng.random() < 0.55:
            tanks.append([round((min(xs)+max(xs))/2 + rng.uniform(-2,2),1),
                          round(h,1),
                          round((min(zs)+max(zs))/2 + rng.uniform(-2,2),1),
                          rng.randint(0,2)])
        nb += 1
    ground.save("ground"); upper.save("upper"); roofs.save("roofs")
    with open(os.path.join(OUT,"colliders.f32"),"wb") as f:
        flat = [v for c in colliders for v in c]
        f.write(struct.pack("<%df"%len(flat), *flat))
    print("buildings", nb, "colliders", len(colliders), "tanks", len(tanks))

    # ---- road graph + markings + props along roads
    nodes = {}; node_list = []; edges = []
    def nid(osm_id, pt):
        if osm_id not in nodes:
            nodes[osm_id] = len(node_list); node_list.append([round(pt[0],1), round(pt[1],1)])
        return nodes[osm_id]
    marks = Geo()
    palms = []; lamps = []
    junction_deg = defaultdict(int)
    for el in els:
        tags = el.get("tags") or {}
        hw = tags.get("highway")
        if el["type"] != "way" or hw not in ROAD_W: continue
        geom = el.get("geometry") or []
        ids = el.get("nodes") or []
        if len(geom) < 2 or len(ids) != len(geom): continue
        pts = [proj(g["lat"], g["lon"]) for g in geom]
        w = ROAD_W[hw]
        try: w = float(tags.get("width") or w)
        except ValueError: pass
        oneway = 1 if tags.get("oneway") in ("yes","true","1") else 0
        for i in range(len(pts)-1):
            a = nid(ids[i], pts[i]); b = nid(ids[i+1], pts[i+1])
            if a == b: continue
            edges.append([a,b,round(w,1),oneway,1 if hw in MAJOR else 0])
            junction_deg[a] += 1; junction_deg[b] += 1
        if hw in MAJOR:
            # centre dashes + edge lines, lamps & palms offset
            acc = 0.0; side = 1
            for i in range(len(pts)-1):
                x0,z0 = pts[i]; x1,z1 = pts[i+1]
                seg = math.hypot(x1-x0, z1-z0)
                if seg < 0.5: continue
                dx,dz = (x1-x0)/seg, (z1-z0)/seg
                nx,nz = -dz, dx
                # dashes every 6m, 3m long
                t = 0.0
                while t < seg:
                    t2 = min(seg, t+3.0)
                    if (acc + t) % 6.0 < 3.0:
                        cx0,cz0 = x0+dx*t, z0+dz*t
                        cx1,cz1 = x0+dx*t2, z0+dz*t2
                        marks.quad([(cx0-nx*0.09,0.16,cz0-nz*0.09),(cx0+nx*0.09,0.16,cz0+nz*0.09),
                                    (cx1+nx*0.09,0.16,cz1+nz*0.09),(cx1-nx*0.09,0.16,cz1-nz*0.09)],
                                   [(0,0),(1,0),(1,1),(0,1)], (1,0.85,0.3))
                    t += 3.0
                # edge lines
                for s in (-1,1):
                    ex0,ez0 = x0+nx*s*(w/2-0.35), z0+nz*s*(w/2-0.35)
                    ex1,ez1 = x1+nx*s*(w/2-0.35), z1+nz*s*(w/2-0.35)
                    marks.quad([(ex0-nx*0.07,0.15,ez0-nz*0.07),(ex0+nx*0.07,0.15,ez0+nz*0.07),
                                (ex1+nx*0.07,0.15,ez1+nz*0.07),(ex1-nx*0.07,0.15,ez1-nz*0.07)],
                               [(0,0),(1,0),(1,1),(0,1)], (0.95,0.95,0.92))
                acc += seg
                if acc > 42:
                    acc = 0.0; side = -side
                    lamps.append([round(x1+nx*side*(w/2+1.2),1), round(z1+nz*side*(w/2+1.2),1),
                                  round(math.atan2(-nx*side,-nz*side),2)])
                    if rng.random() < 0.6:
                        palms.append([round(x1-nx*side*(w/2+2.6),1), round(z1-nz*side*(w/2+2.6),1),
                                      round(rng.uniform(0.85,1.25),2)])
    marks.save("markings", uv=False)
    signals = []
    for n,deg in junction_deg.items():
        if deg >= 4:
            signals.append(node_list[n])
    signals = signals[:60]
    with open(os.path.join(OUT,"graph.json"),"w") as f:
        json.dump({"nodes":node_list,"edges":edges}, f, separators=(",",":"))
    with open(os.path.join(OUT,"props.json"),"w") as f:
        json.dump({"palms":palms,"lamps":lamps,"signals":signals,"tanks":tanks}, f, separators=(",",":"))
    print("nodes",len(node_list),"edges",len(edges),"palms",len(palms),
          "lamps",len(lamps),"signals",len(signals))

if __name__ == "__main__":
    main()
